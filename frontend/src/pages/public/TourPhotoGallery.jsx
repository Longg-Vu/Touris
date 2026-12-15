import { useEffect, useRef, useState } from 'react';
import './TourPhotoGallery.css';

// Ảnh dự phòng nằm trong frontend/public nên luôn có trên production (thư mục /media chỉ chứa ảnh do Admin tải lên).
export const TOUR_PHOTO_PLACEHOLDER = '/photo-unavailable.svg';
// Đường dẫn cũ có thể còn trong dữ liệu tour: vẫn coi là ảnh dự phòng để không hiển thị ảnh hỏng.
const LEGACY_PLACEHOLDER = '/media/tours/photo-unavailable.jpg';

function photoUrl(value) {
  if (typeof value !== 'string') return '';
  const url = value.trim();
  if (!/^(https?:\/\/|\/(?![\\/]))/i.test(url)) return '';
  try {
    new URL(url, window.location.origin);
    return url;
  } catch {
    return '';
  }
}

function imageKey(src) {
  const url = new URL(src, window.location.origin);
  if (url.hostname === 'res.klook.com' && url.pathname.includes('/activities/')) {
    return url.pathname.slice(url.pathname.indexOf('/activities/'));
  }
  if (url.hostname === 'upload.wikimedia.org' || url.hostname === 'thumb.wikimedia.org') {
    return url.pathname.replace('/thumb/', '/').replace(/\/\d+px-[^/]+$/, '');
  }
  return url.origin + url.pathname + url.search;
}

function albumPhotos(cover, gallery) {
  const photos = new Map();
  const coverUrl = photoUrl(cover);
  const coverKey = coverUrl ? imageKey(coverUrl) : null;
  const placeholderKeys = new Set([imageKey(TOUR_PHOTO_PLACEHOLDER), imageKey(LEGACY_PLACEHOLDER)]);

  for (const entry of Array.isArray(gallery) ? gallery : []) {
    const src = photoUrl(typeof entry === 'string' ? entry : entry?.src);
    if (!src) continue;
    const key = imageKey(src);
    if (placeholderKeys.has(key) || photos.has(key)) continue;
    photos.set(key, {
      key, src, alt: entry.alt, author: entry.author, license: entry.license,
      sourceUrl: photoUrl(entry.sourceUrl), licenseUrl: photoUrl(entry.licenseUrl),
    });
  }

  const primary = coverKey && !placeholderKeys.has(coverKey)
    ? photos.get(coverKey) || { key: coverKey, src: coverUrl }
    : null;
  photos.delete(coverKey);
  return primary ? [primary, ...photos.values()] : [...photos.values()];
}

function PhotoLightbox({ name, photos, index, select, close, markBroken }) {
  const dialog = useRef(null);
  const photo = photos[index];
  const hasMultiple = photos.length > 1;

  useEffect(() => {
    if (!dialog.current.open) dialog.current.showModal();
  }, []);

  function move(offset) {
    select(photos[(index + offset + photos.length) % photos.length].key);
  }

  function handleKeyDown(event) {
    if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
      event.preventDefault();
      move(event.key === 'ArrowRight' ? 1 : -1);
    }
  }

  return (
    <dialog
      ref={dialog}
      className="tdp-lightbox-overlay"
      aria-label={`Ảnh của ${name}`}
      onClose={close}
      onKeyDown={handleKeyDown}
      onClick={(event) => {
        if (event.target === event.currentTarget) dialog.current.close();
      }}
    >
      <div className="tdp-lightbox-content">
        <div className="tdp-lightbox-header">
          <div className="tdp-lightbox-title">
            <span className="tdp-lightbox-counter" aria-live="polite">{index + 1} / {photos.length}</span>
            <span className="tdp-lightbox-tourname">{name}</span>
          </div>
          <button type="button" className="tdp-lightbox-close" onClick={() => dialog.current.close()} aria-label="Đóng bộ sưu tập ảnh">×</button>
        </div>

        <div className="tdp-lightbox-stage">
          {hasMultiple && (
            <button type="button" className="tdp-lightbox-nav tdp-lightbox-nav--prev" onClick={() => move(-1)} aria-label="Ảnh trước">‹</button>
          )}
          <img key={photo.key} src={photo.src} alt={photo.alt || name} className="tdp-lightbox-img" onError={() => markBroken(photo.key)} />
          {hasMultiple && (
            <button type="button" className="tdp-lightbox-nav tdp-lightbox-nav--next" onClick={() => move(1)} aria-label="Ảnh tiếp theo">›</button>
          )}
        </div>

        {(photo.alt || photo.sourceUrl) && (
          <p className="tdp-lightbox-credit">
            {photo.alt && <strong>{photo.alt}</strong>}
            {photo.sourceUrl && <a href={photo.sourceUrl} target="_blank" rel="noreferrer">{photo.author || 'Nguồn ảnh'}</a>}
            {photo.licenseUrl && <a href={photo.licenseUrl} target="_blank" rel="noreferrer">{photo.license || 'Giấy phép'}</a>}
          </p>
        )}

        {hasMultiple && (
          <div className="tdp-lightbox-thumbs">
            {photos.map((entry, photoIndex) => (
              <button type="button" key={entry.key} className="tdp-lightbox-thumb-btn"
                aria-label={`Xem ảnh ${photoIndex + 1}`} aria-pressed={photoIndex === index} onClick={() => select(entry.key)}>
                <img src={entry.src} alt="" loading="lazy" onError={() => markBroken(entry.key)} />
              </button>
            ))}
          </div>
        )}
      </div>
    </dialog>
  );
}

export default function TourPhotoGallery({ tour }) {
  const [unavailable, setUnavailable] = useState(() => new Set());
  const [selected, setSelected] = useState(null);
  const photos = albumPhotos(tour.thumbnail, tour.gallery).filter((photo) => !unavailable.has(photo.key));
  const cover = photos[0];
  const thumbnails = photos.slice(1, 5);
  const index = Math.max(0, photos.findIndex((photo) => photo.key === selected));

  function markBroken(key) {
    setUnavailable((previous) => previous.has(key) ? previous : new Set([...previous, key]));
  }

  return (
    <>
      <section className="tdp-gallery" id="tdp-gallery" aria-label="Ảnh tour" data-photo-count={photos.length}>
        <div className="tdp-gallery__feature">
          {cover ? (
            <button type="button" className="tdp-gallery__main" onClick={() => setSelected(cover.key)}
              aria-label={photos.length === 1 ? 'Phóng to ảnh' : `Xem ${photos.length} ảnh`}>
              <img src={cover.src} alt={cover.alt || tour.name} fetchPriority="high" onError={() => markBroken(cover.key)} />
              <span className="tdp-gallery__caption-pill">{photos.length === 1 ? 'Phóng to ảnh' : `Xem ${photos.length} ảnh`}</span>
            </button>
          ) : (
            <div className="tdp-gallery__empty">Chưa có ảnh tour</div>
          )}
          <div className="tdp-gallery-badges">
            {Boolean(tour.is_hot) && <span className="tdp-hot-badge">🔥 Hot</span>}
            {Boolean(tour.is_priority_sale && Number(tour.sale_percent) > 0) && (
              <span className="tdp-sale-badge">⚡ SALE {tour.sale_percent}%</span>
            )}
          </div>
        </div>

        {thumbnails.length > 0 && (
          <div className="tdp-gallery__previews" data-count={thumbnails.length}>
            {thumbnails.map((photo, photoIndex) => (
              <button key={photo.key} type="button" className="tdp-gallery__thumb"
                onClick={() => setSelected(photo.key)} aria-label={`Xem ảnh ${photoIndex + 2}`}>
                <img src={photo.src} alt={photo.alt || ''} loading="lazy" onError={() => markBroken(photo.key)} />
              </button>
            ))}
          </div>
        )}
      </section>

      {selected !== null && cover && (
        <PhotoLightbox name={tour.name} photos={photos} index={index} select={setSelected}
          close={() => setSelected(null)} markBroken={markBroken} />
      )}
    </>
  );
}
