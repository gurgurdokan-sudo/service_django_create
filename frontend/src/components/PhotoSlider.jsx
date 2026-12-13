import { useEffect, useState } from 'react';
import { ChevronLeft, ChevronRight, ImageOff, Pause, Play, ShieldCheck } from 'lucide-react';
import { PUBLIC_PHOTOS } from '../data/facilityData';
import { ImageWithFallback } from './ImageWithFallback';

export function PhotoSlider({ onNavigate }) {
  const publishedPhotos = PUBLIC_PHOTOS.filter((photo) => photo.isPublished);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [isAutoPlay, setIsAutoPlay] = useState(false);

  const total = publishedPhotos.length;
  const safeIndex = total > 0 ? currentIndex % total : 0;
  const currentPhoto = total > 0 ? publishedPhotos[safeIndex] : null;

  const handlePrev = () => {
    if (total === 0) return;
    setCurrentIndex((prev) => (prev - 1 + total) % total);
  };

  const handleNext = () => {
    if (total === 0) return;
    setCurrentIndex((prev) => (prev + 1) % total);
  };

  useEffect(() => {
    if (!isAutoPlay || total <= 1) {
      return;
    }
    const timer = window.setInterval(() => {
      setCurrentIndex((prev) => (prev + 1) % total);
    }, 4500);

    return () => window.clearInterval(timer);
  }, [isAutoPlay, total]);

  const handleKeyDown = (event) => {
    if (event.key === 'ArrowLeft') {
      event.preventDefault();
      handlePrev();
    } else if (event.key === 'ArrowRight') {
      event.preventDefault();
      handleNext();
    }
  };

  return (
    <section
      id="section-gallery"
      aria-labelledby="gallery-heading"
      className="py-8 sm:py-12"
      onKeyDown={handleKeyDown}
    >
      {/* Section Header */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 mb-8">
        <div>
          <p className="text-sm font-bold text-amber-700">施設の様子</p>
          <h1
            id="gallery-heading"
            className="mt-1 font-display text-3xl sm:text-4xl font-black text-stone-900 text-balance"
          >
            写真で見る、民の家の毎日
          </h1>
          <p className="mt-2 text-base text-stone-600 max-w-2xl">
            明るいリビングや季節のお花がお迎えする玄関、手づくりの昼食など、施設の雰囲気をご覧いただけます。
          </p>
        </div>

        {/* Autoplay + Counter toolbar */}
        {total > 0 && (
          <div className="flex items-center gap-3 shrink-0">
            <span className="font-num text-base font-bold text-stone-800 px-3 py-2 bg-white border border-stone-200 rounded-xl">
              {String(safeIndex + 1).padStart(2, '0')} / {String(total).padStart(2, '0')}
            </span>
            {total > 1 && (
              <button
                type="button"
                onClick={() => setIsAutoPlay((prev) => !prev)}
                aria-pressed={isAutoPlay}
                className={`inline-flex items-center gap-2 min-h-[44px] px-4 py-2 rounded-xl border text-sm font-bold transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                  isAutoPlay
                    ? 'bg-amber-100 border-amber-300 text-amber-900'
                    : 'bg-white border-stone-200 text-stone-700 hover:bg-stone-50'
                }`}
              >
                {isAutoPlay ? (
                  <>
                    <Pause className="w-4 h-4 shrink-0" aria-hidden="true" />
                    <span>一時停止</span>
                  </>
                ) : (
                  <>
                    <Play className="w-4 h-4 shrink-0" aria-hidden="true" />
                    <span>自動切り替え</span>
                  </>
                )}
              </button>
            )}
          </div>
        )}
      </div>

      {/* Main Slider Frame or Graceful Empty State */}
      {total === 0 || !currentPhoto ? (
        <div className="bg-white rounded-3xl border border-stone-200 p-10 text-center">
          <div className="w-12 h-12 rounded-2xl bg-amber-50 border border-amber-200 flex items-center justify-center mx-auto mb-3">
            <ImageOff className="w-5 h-5 text-amber-700" aria-hidden="true" />
          </div>
          <h2 className="font-display text-lg font-bold text-stone-900">
            ただいま公開用写真を準備しております
          </h2>
          <p className="mt-2 text-sm text-stone-600 max-w-md mx-auto">
            施設の雰囲気は実際のご見学でもご案内しております。お気軽にお問い合わせください。
          </p>
        </div>
      ) : (
        <div
          role="region"
          aria-roledescription="carousel"
          aria-label="民の家 公開写真スライダー"
          tabIndex={0}
          className="bg-white rounded-3xl border border-stone-200 p-4 sm:p-6 shadow-[0_8px_30px_rgb(28,25,23,0.04)]"
        >
          <div className="relative rounded-2xl overflow-hidden bg-stone-100 aspect-16/10 sm:aspect-16/9">
            <ImageWithFallback
              key={currentPhoto.id}
              src={currentPhoto.src}
              alt={currentPhoto.alt}
              fallbackTitle={currentPhoto.title}
              className="w-full h-full object-cover"
            />

            {total > 1 && (
              <>
                <div className="absolute inset-y-0 left-3 sm:left-4 flex items-center">
                  <button
                    type="button"
                    onClick={handlePrev}
                    aria-label="前の写真へ"
                    className="w-11 h-11 sm:w-12 sm:h-12 rounded-2xl bg-white/95 hover:bg-amber-400 text-stone-900 border border-stone-200 shadow-md flex items-center justify-center transition-colors cursor-pointer"
                  >
                    <ChevronLeft className="w-6 h-6" aria-hidden="true" />
                  </button>
                </div>
                <div className="absolute inset-y-0 right-3 sm:right-4 flex items-center">
                  <button
                    type="button"
                    onClick={handleNext}
                    aria-label="次の写真へ"
                    className="w-11 h-11 sm:w-12 sm:h-12 rounded-2xl bg-white/95 hover:bg-amber-400 text-stone-900 border border-stone-200 shadow-md flex items-center justify-center transition-colors cursor-pointer"
                  >
                    <ChevronRight className="w-6 h-6" aria-hidden="true" />
                  </button>
                </div>
              </>
            )}
          </div>

          {/* Caption & Description Area */}
          <div className="mt-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4 px-1">
            <div>
              <div className="flex items-center gap-2 text-xs font-bold text-amber-700">
                <span>{currentPhoto.category}</span>
                <span aria-hidden="true">·</span>
                <span className="font-num">
                  写真 {safeIndex + 1} / {total}
                </span>
              </div>
              <h2 className="mt-1 font-display text-xl sm:text-2xl font-bold text-stone-900">
                {currentPhoto.title}
              </h2>
              <p className="mt-1.5 text-sm sm:text-base text-stone-600 leading-relaxed max-w-3xl">
                {currentPhoto.caption}
              </p>
            </div>

            {total > 1 && (
              <div className="flex items-center gap-2 shrink-0">
                <button
                  type="button"
                  onClick={handlePrev}
                  className="min-h-[44px] px-4 py-2 rounded-xl border border-stone-200 bg-stone-50 hover:bg-stone-100 text-sm font-bold text-stone-800 transition-colors whitespace-nowrap cursor-pointer"
                >
                  前へ
                </button>
                <button
                  type="button"
                  onClick={handleNext}
                  className="min-h-[44px] px-4 py-2 rounded-xl bg-amber-500 hover:bg-amber-600 text-sm font-bold text-stone-950 transition-colors whitespace-nowrap cursor-pointer"
                >
                  次へ
                </button>
              </div>
            )}
          </div>

          {/* Thumbnail Strip */}
          {total > 1 && (
            <div className="mt-6 pt-5 border-t border-stone-100 grid grid-cols-2 sm:grid-cols-5 gap-3">
              {publishedPhotos.map((photo, index) => {
                const isSelected = index === safeIndex;
                return (
                  <button
                    key={photo.id}
                    type="button"
                    onClick={() => setCurrentIndex(index)}
                    aria-current={isSelected ? 'true' : undefined}
                    className={`group text-left rounded-xl overflow-hidden border-2 transition-all cursor-pointer p-1.5 ${
                      isSelected
                        ? 'border-amber-500 bg-amber-50/70'
                        : 'border-stone-200/80 bg-white hover:border-stone-300'
                    }`}
                  >
                    <div className="rounded-lg overflow-hidden aspect-4/3 bg-stone-100">
                      <ImageWithFallback
                        src={photo.src}
                        alt={photo.alt}
                        fallbackTitle={photo.title}
                        className="w-full h-full object-cover"
                      />
                    </div>
                    <p
                      className={`mt-1.5 px-1 text-xs font-bold truncate ${
                        isSelected ? 'text-amber-900' : 'text-stone-700'
                      }`}
                    >
                      {photo.title}
                    </p>
                  </button>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Privacy & Public Photo Policy Note + CTA */}
      <div className="mt-6 rounded-2xl bg-emerald-50/70 border border-emerald-200 p-5 sm:p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-start gap-3">
          <ShieldCheck
            className="w-5 h-5 text-emerald-700 mt-0.5 shrink-0"
            aria-hidden="true"
          />
          <div>
            <p className="text-sm font-bold text-stone-900">
              公開用写真の掲載方針について
            </p>
            <p className="mt-1 text-sm text-stone-600">
              ご利用者様の個人情報や日々の記録（日報・氏名等）は公開せず、掲載確認済みの公開用写真のみを掲載しています。実際のご見学も随時受付中です。
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => onNavigate('contact')}
          className="px-5 py-2.5 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-sm font-bold transition-colors whitespace-nowrap shrink-0 cursor-pointer"
        >
          見学を相談する
        </button>
      </div>
    </section>
  );
}
