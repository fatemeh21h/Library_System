from django.urls import path
from . import views

urlpatterns = [
    path('', views.BookListView.as_view(), name='book_list'),
    path('book/<int:pk>/', views.BookDetailView.as_view(), name='book_detail'),
    path('book/add/', views.BookCreateView.as_view(), name='book_add'),
    path('borrow/add/', views.BorrowingCreateView.as_view(), name='borrow_add'),
    path('borrow/request/<int:book_id>/', views.request_borrow, name='request_borrow'),
    path('my-borrowings/', views.MyBorrowingsView.as_view(), name='my_borrowings'),
    path('manage-borrowings/', views.ManageBorrowingsView.as_view(), name='manage_borrowings'),
    path('return-book/<int:borrow_id>/', views.return_book, name='return_book'),
    path('reserve/<int:book_id>/', views.reserve_book, name='reserve_book'),
    path('renew/<int:borrow_id>/', views.renew_borrowing, name='renew_borrowing'),
    path('confirm-return/<int:borrow_id>/', views.confirm_return_book, name='confirm_return_book'),
    path('my-reservations/', views.MyReservationsView.as_view(), name='my_reservations'),
    path('manage-reservations/', views.ManageReservationsView.as_view(), name='manage_reservations'),
]
