import { useEffect, useState } from 'react';
import { ArrowRight, ChevronLeft, ChevronRight } from 'lucide-react';
import { FACILITY_HIGHLIGHTS, FACILITY_INFO, HERO_PHOTO } from '../data/facilityData';
import { ImageWithFallback } from './ImageWithFallback';

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? '';
const PUBLIC_ENTRIES_URL = `${API_BASE}/diary/api/public_entries/`;
const FIXED_HERO_IMAGE_SRC =
  HERO_PHOTO?.src || '/assets/hero_taminoie_living_1796873289190-C0Zi4S-b.jpg';

function formatDate(isoDate) {
  if (!isoDate) return '';
  const [y, m, d] = isoDate.split('-');
  return `${y}年${Number(m)}月${Number(d)}日`;
}

export function Hero({ onNavigate }) {
  const [entries, setEntries] = useState([]);
  const [currentIndex, setCurrentIndex] = useState(0);

  useEffect(() => {
    const controller = new AbortController();

    async function fetchPublicEntries() {
      try {
        const res = await fetch(PUBLIC_ENTRIES_URL, { signal: controller.signal });
        if (!res.ok) return;
        const data = await res.json();
        if (Array.isArray(data) && data.length > 0) {
          setEntries(data);
          setCurrentIndex(0);
        }
      } catch (err) {
        if (err.name !== 'AbortError') {
          // 取得失敗時は施設だよりオーバーレイを非表示にし、固定画像のみ表示
          setEntries([]);
        }
      }
    }

    fetchPublicEntries();
    return () => controller.abort();
  }, []);

  // 6秒ごとに自動スライド
  useEffect(() => {
    if (entries.length <= 1) return;
    const timer = setInterval(() => {
      setCurrentIndex((prev) => (prev + 1) % entries.length);
    }, 6000);
    return () => clearInterval(timer);
  }, [entries.length]);

  const hasEntries = entries.length > 0;
  const currentEntry = hasEntries ? entries[currentIndex] : null;

  const handlePrev = () => {
    setCurrentIndex((prev) => (prev - 1 + entries.length) % entries.length);
  };

  const handleNext = () => {
    setCurrentIndex((prev) => (prev + 1) % entries.length);
  };

  const infoRows = [
    { label: '所在地', value: FACILITY_INFO?.address },
    { label: 'TEL / FAX', value: FACILITY_INFO?.telFax },
    { label: '運営法人', value: FACILITY_INFO?.operator },
    { label: '定員', value: FACILITY_INFO?.capacity },
    { label: '営業時間', value: FACILITY_INFO?.hours },
    { label: 'アクセス', value: FACILITY_INFO?.access },
  ].filter((row) => Boolean(row.value));

  return (
    <section aria-labelledby="hero-heading" className="pt-8 sm:pt-12 pb-8">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-10 items-stretch">
        {/* Left column: Pop catchphrase, intro, single primary CTA */}
        <div className="lg:col-span-6 flex flex-col justify-between bg-white rounded-3xl border border-stone-200 p-7 sm:p-10 shadow-[0_8px_30px_rgb(28,25,23,0.04)]">
          <div>
            <p className="text-sm font-bold text-emerald-700 tracking-wide">
              デイサービス・宅老所 民の家（たみのいえ）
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
              民家を利用したアットホーム空間で、お一人おひとりの心と身体に寄り添いながら、みんなで食卓を囲んだり、のんびり入浴したりと、その方のペースに合わせた毎日をお過ごしいただけます。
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

        {/* Right column: Fixed Hero photo + optional public diary overlay */}
        <div className="lg:col-span-6 flex">
          <div className="relative w-full min-h-[260px] lg:min-h-full rounded-3xl overflow-hidden border-2 border-stone-200 bg-amber-50 shadow-[8px_8px_0_#fde68a]">
            <ImageWithFallback
              src={FIXED_HERO_IMAGE_SRC}
              alt={HERO_PHOTO?.alt || '民の家 リビングスペース'}
              fallbackTitle="民の家 リビングスペース"
              className="w-full h-full object-cover aspect-16/9 lg:aspect-auto"
            />

            {hasEntries && currentEntry ? (
              <>
                {/* 記事オーバーレイ（日付・タイトル・本文） */}
                <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-stone-950/90 via-stone-950/60 to-transparent p-6 sm:p-7">
                  <p className="text-xs font-medium text-amber-200">
                    施設だより · {formatDate(currentEntry.date)}
                  </p>
                  <h2 className="mt-1 text-base sm:text-lg font-display font-bold text-white line-clamp-1">
                    {currentEntry.title}
                  </h2>
                  {currentEntry.body && (
                    <p className="mt-1.5 text-xs sm:text-sm text-stone-200 leading-relaxed line-clamp-3 whitespace-pre-wrap">
                      {currentEntry.body}
                    </p>
                  )}

                  {/* ドットインジケーター（2件以上） */}
                  {entries.length > 1 && (
                    <div className="mt-3 flex items-center gap-1.5" role="tablist" aria-label="公開日報スライド">
                      {entries.map((entry, idx) => (
                        <button
                          key={entry.id}
                          type="button"
                          role="tab"
                          aria-selected={idx === currentIndex}
                          aria-label={`${idx + 1}件目の記事を表示`}
                          onClick={() => setCurrentIndex(idx)}
                          className={`h-1.5 rounded-full transition-all cursor-pointer ${
                            idx === currentIndex
                              ? 'w-6 bg-amber-400'
                              : 'w-2 bg-white/50 hover:bg-white/80'
                          }`}
                        />
                      ))}
                    </div>
                  )}
                </div>

                {/* 前へ・次へボタン（2件以上） */}
                {entries.length > 1 && (
                  <>
                    <button
                      type="button"
                      onClick={handlePrev}
                      aria-label="前の記事へ"
                      className="absolute left-3 top-1/2 -translate-y-1/2 w-9 h-9 rounded-full bg-stone-950/50 hover:bg-stone-950/75 text-white flex items-center justify-center transition-colors cursor-pointer"
                    >
                      <ChevronLeft className="w-5 h-5" aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      onClick={handleNext}
                      aria-label="次の記事へ"
                      className="absolute right-3 top-1/2 -translate-y-1/2 w-9 h-9 rounded-full bg-stone-950/50 hover:bg-stone-950/75 text-white flex items-center justify-center transition-colors cursor-pointer"
                    >
                      <ChevronRight className="w-5 h-5" aria-hidden="true" />
                    </button>
                  </>
                )}
              </>
            ) : (
              <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-stone-950/75 via-stone-950/30 to-transparent p-6 sm:p-7">
                <p className="text-xs font-medium text-amber-200">
                  {HERO_PHOTO?.captionTitle || '民の家 リビングスペース'}
                </p>
                <p className="mt-1 text-sm sm:text-base font-bold text-white">
                  {HERO_PHOTO?.captionSubtitle || '家庭的な雰囲気の中で安心して過ごせる空間'}
                </p>
              </div>
            )}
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

      {/* Facility Info */}
      {infoRows.length > 0 && (
        <div className="mt-6 bg-white rounded-3xl border border-stone-200 p-6 sm:p-8">
          <h2 className="font-display text-lg font-bold text-stone-900">
            施設概要
          </h2>
          <dl className="mt-4 grid grid-cols-1 md:grid-cols-2 gap-x-8 gap-y-3 text-sm">
            {infoRows.map((row) => (
              <div
                key={row.label}
                className="flex flex-col sm:flex-row sm:gap-4 py-2 border-b border-stone-100"
              >
                <dt className="w-28 shrink-0 font-bold text-stone-700">
                  {row.label}
                </dt>
                <dd className="text-stone-600 whitespace-pre-line">
                  {row.value}
                </dd>
              </div>
            ))}
          </dl>
        </div>
      )}
    </section>
  );
}