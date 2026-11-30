from django.core.management.base import BaseCommand

from bookings.services import auto_complete_past_bookings


class Command(BaseCommand):
    help = (
        'Tự động chuyển các đơn đặt tour "Đã xác nhận" đã qua ngày khởi hành '
        'sang "Hoàn thành" và gửi email cảm ơn / mời đánh giá cho khách.'
    )

    def handle(self, *args, **options):
        count = auto_complete_past_bookings(force=True, wait_for_emails=True)
        self.stdout.write(self.style.SUCCESS(f'[OK] Đã tự động hoàn thành {count} đơn đặt tour.'))
