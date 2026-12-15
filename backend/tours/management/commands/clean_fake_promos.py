"""
CLEAN FAKE PROMOS COMMAND
=========================
Dọn sạch các nhãn `promo` giảm giá ảo từ dữ liệu crawl cũ (VD: 'Sale • Giảm 10%',
'Giảm 15% Sale', 'Klook chọn lọc') ở các tour đang có sale_percent == 0.
An toàn khi chạy trên production: không đụng tới tour đang bật Flash Sale thật (sale_percent > 0).
"""

from django.core.management.base import BaseCommand
from tours.models import Tour
from tours.serializers import sanitize_promo_for_sale


class Command(BaseCommand):
    help = 'Xoá các nhãn promo giảm giá ảo ở những tour không có giảm giá thật (sale_percent == 0).'

    def handle(self, *args, **options):
        cleaned = 0
        qs = Tour.objects.filter(sale_percent=0).exclude(promo__isnull=True).exclude(promo='')
        for tour in qs:
            sanitized = sanitize_promo_for_sale(tour.promo, tour.sale_percent)
            if sanitized != (tour.promo or '').strip():
                tour.promo = sanitized
                tour.save(update_fields=['promo', 'updated_at'])
                cleaned += 1

        self.stdout.write(
            self.style.SUCCESS(f'Đã dọn sạch nhãn giảm giá ảo cho {cleaned} tour (giữ nguyên các tour Flash Sale thật).')
        )
