import { ArrowRight } from 'lucide-react';
import { FACILITY_HIGHLIGHTS, HERO_PHOTO } from '../data/facilityData';
import { ImageWithFallback } from './ImageWithFallback';

export function Hero({ onNavigate }) {
  return (
    <section aria-labelledby="hero-heading" className="pt-8 sm:pt-12 pb-8">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-10 items-stretch">
        {/* Left column: Pop catchphrase, intro, single primary CTA */}
        <div className="lg:col-span-6 flex flex-col justify-between bg-white rounded-3xl border border-stone-200 p-7 sm:p-10 shadow-[0_8px_30px_rgb(28,25,23,0.04)]">
          <div>
            <p className="text-sm font-bold text-emerald-700 tracking-wide">
              地域ケアホーム · 民の家（たみのいえ）
            </p>
            <h1
              id="hero-heading"
              className="mt-4 font-display font-black text-stone-900 leading-[1.2] tracking-tight text-balance"
              style={{ fontSize: 'clamp(2.15rem, 3.8vw, 3.25rem)' }}
            >
              その人らしく、
              <br />
              笑顔で過ごせる
              <wbr />
              場所。
            </h1>
            <p className="mt-5 text-base text-stone-600 leading-relaxed max-w-xl">
              「民の家」は、おひとりおひとりのペースや暮らしのリズムを大切にする家庭的な施設です。
              木のぬくもりあふれる空間で、温かいお食事やおしゃべりを楽しみながら、安心の毎日をお過ごしいただけます。
            </p>
          </div>

          <div className="mt-8 pt-6 border-t border-stone-100 flex flex-wrap items-center gap-5">
            <button
              type="button"
              onClick={() => onNavigate('gallery')}
              className="inline-flex items-center justify-center gap-2.5 px-6 py-3.5 rounded-2xl bg-amber-500 hover:bg-amber-600 text-stone-950 font-display font-bold text-base transition-colors whitespace-nowrap shrink-0 cursor-pointer shadow-[0_4px_0_#d97706] active:translate-y-0.5"
            >
              <span>施設の様子を見る</span>
              <ArrowRight className="w-4 h-4 shrink-0" aria-hidden="true" />
            </button>

            <button
              type="button"
              onClick={() => onNavigate('contact')}
              className="inline-flex items-center justify-center px-3 py-2.5 text-sm font-bold text-stone-700 hover:text-amber-700 underline decoration-amber-400 decoration-2 underline-offset-4 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              ご相談・お問い合わせについて
            </button>
          </div>
        </div>

        {/* Right column: Dominant 16:9 focal image */}
        <div className="lg:col-span-6 flex">
          <div className="relative w-full min-h-[260px] lg:min-h-full rounded-3xl overflow-hidden border-2 border-stone-200 bg-amber-50 shadow-[8px_8px_0_#fde68a]">
            <ImageWithFallback
              src={HERO_PHOTO.src}
              alt={HERO_PHOTO.alt}
              fallbackTitle="民の家 リビングスペース"
              className="w-full h-full object-cover aspect-16/9 lg:aspect-auto"
            />
            <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-stone-950/75 via-stone-950/30 to-transparent p-6 sm:p-7">
              <p className="text-xs font-medium text-amber-200">
                公開用写真 · {HERO_PHOTO.captionTitle}
              </p>
              <p className="mt-1 text-sm sm:text-base font-bold text-white">
                {HERO_PHOTO.captionSubtitle}
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* 4-column Highlights Strip placed cleanly below Hero split */}
      <div className="mt-8 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {FACILITY_HIGHLIGHTS.map((item) => (
          <div
            key={item.number}
            className="bg-white rounded-2xl border border-stone-200 p-5 flex flex-col justify-between"
          >
            <div>
              <span className="font-num text-sm font-bold text-amber-600">
                {item.number}.
              </span>
              <h2 className="mt-1.5 font-display text-base font-bold text-stone-900">
                {item.title}
              </h2>
            </div>
            <p className="mt-2 text-sm text-stone-600 leading-relaxed">
              {item.description}
            </p>
          </div>
        ))}
      </div>
    </section>
  );
}
