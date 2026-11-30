from django.contrib import admin
from .models import Booking, PaymentTransaction


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display  = ('id', 'booking_code', 'user', 'tour', 'travel_date', 'total_price', 'status', 'payment_status', 'payment_method', 'created_at')
    list_filter   = ('status', 'payment_status', 'payment_method', 'travel_date', 'created_at')
    search_fields = ('booking_code', 'user__username', 'user__email', 'tour__name', 'contact_name', 'contact_phone')
    ordering      = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at', 'price_adult', 'price_child', 'total_price')

    fieldsets = (
        ('Thông tin đặt tour', {
            'fields': ('user', 'tour', 'booking_code', 'travel_date', 'num_adults', 'num_children'),
        }),
        ('Thông tin liên hệ', {
            'fields': ('contact_name', 'contact_phone', 'contact_email', 'special_request'),
        }),
        ('Giá tiền & Thanh toán', {
            'fields': ('price_adult', 'price_child', 'total_price', 'payment_status', 'payment_method', 'paid_at', 'expires_at'),
        }),
        ('Trạng thái & Thời gian', {
            'fields': ('status', 'created_at', 'updated_at'),
        }),
    )


@admin.register(PaymentTransaction)
class PaymentTransactionAdmin(admin.ModelAdmin):
    list_display  = ('id', 'txn_ref', 'booking', 'provider', 'amount', 'status', 'bank_code', 'provider_txn_no', 'created_at')
    list_filter   = ('provider', 'status', 'bank_code', 'created_at')
    search_fields = ('txn_ref', 'provider_txn_no', 'booking__booking_code', 'booking__contact_phone')
    ordering      = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at', 'raw_response')
