from django.shortcuts import render, get_object_or_404, redirect
from django.views.generic import ListView, CreateView, DetailView
from django.urls import reverse_lazy
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib import messages
from django.db.models import Q, Value
from django.db.models.functions import Concat
from datetime import date, timedelta
from django.utils import timezone
from .models import Book, Borrowing, Reservation
from .forms import BookForm, BorrowingForm


# 1. نمایش لیست کتاب‌ها (برای همه کاربران)
class BookListView(ListView):
    model = Book
    template_name = 'library/book_list.html'
    context_object_name = 'books'
    ordering = ['-id']

    def get_queryset(self):
        query = self.request.GET.get('q')
        if query:
            matching_genres = []
            for code, label in Book.GENRE_CHOICES:
                if query == label:
                    matching_genres.append(code)

            return Book.objects.annotate(
                full_name=Concat('author__first_name', Value(' '), 'author__last_name')
            ).filter(
                Q(title__icontains=query) |
                Q(author__first_name__icontains=query) |
                Q(author__last_name__icontains=query) |
                Q(full_name__icontains=query) |
                Q(genre__in=matching_genres)
            ).distinct()

        return Book.objects.all()


# 2. نمایش جزئیات یک کتاب خاص
class BookDetailView(DetailView):
    model = Book
    template_name = 'library/book_detail.html'
    context_object_name = 'book'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.user.is_authenticated:
            context['has_borrowed'] = Borrowing.objects.filter(
                member=self.request.user,
                book=self.object,
                is_returned=False
            ).exists()
        else:
            context['has_borrowed'] = False
        return context


# 3. ثبت کتاب جدید (فقط برای کتابدار)
class BookCreateView(LoginRequiredMixin, UserPassesTestMixin, CreateView):
    model = Book
    form_class = BookForm
    template_name = 'library/book_form.html'
    success_url = reverse_lazy('book_list')

    def test_func(self):
        return self.request.user.role == 'librarian'


# 4. ثبت امانت جدید (فقط برای کتابدار)
class BorrowingCreateView(LoginRequiredMixin, UserPassesTestMixin, CreateView):
    model = Borrowing
    form_class = BorrowingForm
    template_name = 'library/borrowing_form.html'
    success_url = reverse_lazy('manage_borrowings')

    def test_func(self):
        return self.request.user.role == 'librarian'

    def form_valid(self, form):
        # ۱. چک کردن موجودی
        book = form.instance.book
        if book.available_copies <= 0:
            form.add_error('book', 'این کتاب در حال حاضر موجود نیست و نمی‌توان امانت داد!')
            return self.form_invalid(form)

        # ۲. تنظیم خودکار تاریخ‌ها
        from datetime import date, timedelta
        form.instance.borrow_date = date.today()  # تاریخ امروز
        form.instance.due_date = date.today() + timedelta(days=14)  # ۱۴ روز بعد

        # ۳. ذخیره فرم
        response = super().form_valid(form)

        # ۴. کم کردن موجودی
        book.available_copies -= 1
        book.save()

        messages.success(self.request,
                         f"کتاب «{book.title}» با موفقیت به {form.instance.member.username} امانت داده شد.")
        return response


# 5. درخواست امانت کتاب (برای اعضای کتابخانه) - این بخش جا افتاده بود
def request_borrow(request, book_id):
    if not request.user.is_authenticated:
        return redirect('login')

    book = get_object_or_404(Book, pk=book_id)

    if Borrowing.objects.filter(member=request.user, book=book, is_returned=False).exists():
        messages.error(request, "شما در حال حاضر یک نسخه از این کتاب را در دست دارید و نمی‌توانید دوباره امانت بگیرید.")
        return redirect('book_detail', pk=book.pk)

    if book.available_copies > 0:
        Borrowing.objects.create(
            member=request.user,
            book=book,
            due_date=date.today() + timedelta(days=14)
        )
        book.available_copies -= 1
        book.save()
        messages.success(request, f"کتاب «{book.title}» با موفقیت امانت گرفته شد.")
        return redirect('book_detail', pk=book.pk)
    else:
        messages.error(request, "این کتاب در حال حاضر موجود نیست.")
        return redirect('book_detail', pk=book.pk)


# 6. مشاهده کتاب‌های امانت گرفته شده توسط کاربر
class MyBorrowingsView(LoginRequiredMixin, ListView):
    model = Borrowing
    template_name = 'library/my_borrowings.html'
    context_object_name = 'borrowings'

    def get_queryset(self):
        return Borrowing.objects.filter(member=self.request.user).order_by('-borrow_date')


# 7. مدیریت امانت‌ها (فقط برای کتابدار)
class ManageBorrowingsView(LoginRequiredMixin, UserPassesTestMixin, ListView):
    model = Borrowing
    template_name = 'library/manage_borrowings.html'
    context_object_name = 'borrowings'

    def test_func(self):
        return self.request.user.role == 'librarian'

    def get_queryset(self):
        query = self.request.GET.get('q')
        queryset = Borrowing.objects.filter(is_returned=False).order_by('due_date')

        if query:
            queryset = queryset.filter(
                Q(member__username__icontains=query) |
                Q(member__first_name__icontains=query) |
                Q(member__last_name__icontains=query)
            ).distinct()

        return queryset


# 8. ثبت بازگشت کتاب و محاسبه جریمه (فقط کتابدار)
def return_book(request, borrow_id):
    if not request.user.is_authenticated or request.user.role != 'librarian':
        return redirect('login')

    borrowing = get_object_or_404(Borrowing, pk=borrow_id)

    if not borrowing.is_returned:
        borrowing.is_returned = True
        borrowing.return_date = timezone.now().date()

        if borrowing.return_date > borrowing.due_date:
            days_late = (borrowing.return_date - borrowing.due_date).days
            borrowing.penalty = days_late * 5000

        borrowing.save()

        book = borrowing.book
        if book.available_copies < book.total_copies:
            book.available_copies += 1
            book.save()

    return redirect('manage_borrowings')


# 9. رزرو کتاب (برای کتاب‌های ناموجود)
def reserve_book(request, book_id):
    if not request.user.is_authenticated:
        return redirect('login')

    book = get_object_or_404(Book, pk=book_id)

    if book.available_copies > 0:
        messages.error(request, "این کتاب موجود است، نیازی به رزرو نیست!")
        return redirect('book_list')

    if Reservation.objects.filter(member=request.user, book=book, is_active=True).exists():
        messages.error(request, "شما قبلاً این کتاب را رزرو کرده‌اید.")
        return redirect('book_list')

    Reservation.objects.create(member=request.user, book=book)
    messages.success(request, f"کتاب «{book.title}» با موفقیت رزرو شد. در صورت موجود شدن به شما اطلاع داده می‌شود.")
    return redirect('book_list')


# 10. تمدید امانت (برای اعضا)
def renew_borrowing(request, borrow_id):
    if not request.user.is_authenticated:
        return redirect('login')

    borrowing = get_object_or_404(Borrowing, pk=borrow_id, member=request.user)

    if borrowing.is_returned:
        messages.error(request, "این کتاب قبلاً بازگردانده شده است.")
        return redirect('my_borrowings')

    if borrowing.is_renewed:
        messages.error(request, "شما به حداکثر تعداد تمدید رسیده‌اید و امکان تمدید مجدد وجود ندارد.")
        return redirect('my_borrowings')

    borrowing.due_date = borrowing.due_date + timedelta(days=14)
    borrowing.is_renewed = True
    borrowing.save()

    messages.success(request, f"امانت کتاب «{borrowing.book.title}» با موفقیت تا تاریخ {borrowing.due_date} تمدید شد.")
    return redirect('my_borrowings')


# 11. نمایش صفحه تایید بازگشت کتاب و جریمه
def confirm_return_book(request, borrow_id):
    if not request.user.is_authenticated or request.user.role != 'librarian':
        return redirect('login')

    borrowing = get_object_or_404(Borrowing, pk=borrow_id)

    penalty = 0
    if timezone.now().date() > borrowing.due_date:
        days_late = (timezone.now().date() - borrowing.due_date).days
        penalty = days_late * 5000

    return render(request, 'library/confirm_return.html', {
        'borrowing': borrowing,
        'penalty': penalty
    })


# 12. مشاهده رزروهای کاربر (برای عضو)
class MyReservationsView(LoginRequiredMixin, ListView):
    model = Reservation
    template_name = 'library/my_reservations.html'
    context_object_name = 'reservations'

    def get_queryset(self):
        return Reservation.objects.filter(member=self.request.user).order_by('-reservation_date')


# 13. مدیریت رزروها (برای کتابدار)
class ManageReservationsView(LoginRequiredMixin, UserPassesTestMixin, ListView):
    model = Reservation
    template_name = 'library/manage_reservations.html'
    context_object_name = 'reservations'

    def test_func(self):
        return self.request.user.role == 'librarian'

    def get_queryset(self):
        return Reservation.objects.filter(is_active=True).select_related('book', 'member').order_by('-reservation_date')