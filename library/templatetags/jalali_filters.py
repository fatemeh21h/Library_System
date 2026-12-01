import jdatetime
from django import template
from datetime import datetime, date

register = template.Library()


@register.filter(name='to_jalali')
def to_jalali(value, fmt='%Y/%m/%d'):
    if value:
        try:

            if isinstance(value, datetime):
                value = value.date()


            if isinstance(value, date):
                jalali_date = jdatetime.date.fromgregorian(date=value)
                return jalali_date.strftime(fmt)

            return value
        except Exception:
            return value
    return ""