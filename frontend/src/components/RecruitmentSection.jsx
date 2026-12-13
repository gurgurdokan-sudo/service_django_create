import { useState } from 'react';
import { Clock, MapPin, Phone } from 'lucide-react';
import { OFFICE_INFO, RECRUIT_CONFIG, RECRUIT_JOBS } from '../data/facilityData';

const FILTER_OPTIONS = ['すべて', '介護スタッフ', '生活相談員', '看護・機能訓練'];

export function RecruitmentSection({ onNavigate }) {
  const [selectedFilter, setSelectedFilter] = useState('すべて');

  const publishedJobs = RECRUIT_JOBS.filter((job) => job.isPublished);
  const filteredJobs =
    selectedFilter === 'すべて'
      ? publishedJobs
      : publishedJobs.filter((job) => job.category === selectedFilter);

  return (
    <section
      id="section-recruit"
      aria-labelledby="recruit-heading"
      className="py-8 sm:py-12"
    >
      {/* Header & Workplace Intro */}
      <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-6 mb-8">
        <div>
          <p className="text-sm font-bold text-emerald-700">スタッフ募集</p>
          <h1
            id="recruit-heading"
            className="mt-1 font-display text-3xl sm:text-4xl font-black text-stone-900 break-keep"
          >
            いっしょに<wbr />温かい時間を<wbr />つくる<wbr />仲間を<wbr />募集しています
          </h1>
          <p className="mt-3 text-base text-stone-600 max-w-2xl leading-relaxed">
            お一人おひとりのペースを大切にしながら、落ち着いた雰囲気の中で丁寧に関われる職場です。
            未経験の方やブランクがある方も、チームみんなで支え合っています。
          </p>
        </div>

        {/* Interactive Category Filter */}
        {RECRUIT_CONFIG.isHiringActive && publishedJobs.length > 0 && (
          <div
            role="group"
            aria-label="募集職種の絞り込み"
            className="inline-flex flex-wrap items-center gap-1.5 p-1.5 bg-white border border-stone-200 rounded-2xl shrink-0"
          >
            {FILTER_OPTIONS.map((category) => {
              const isActive = selectedFilter === category;
              return (
                <button
                  key={category}
                  type="button"
                  onClick={() => setSelectedFilter(category)}
                  aria-pressed={isActive}
                  className={`min-h-[40px] px-3.5 py-1.5 rounded-xl text-xs sm:text-sm font-bold transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                    isActive
                      ? 'bg-amber-500 text-stone-950'
                      : 'text-stone-600 hover:text-stone-900 hover:bg-stone-100'
                  }`}
                >
                  {category}
                </button>
              );
            })}
          </div>
        )}
      </div>

      {/* Job Cards or Hiring Paused State */}
      {!RECRUIT_CONFIG.isHiringActive || publishedJobs.length === 0 ? (
        <div className="bg-white rounded-3xl border border-stone-200 p-8 sm:p-10 text-center">
          <h2 className="font-display text-xl font-bold text-stone-900">
            現在の募集状況について
          </h2>
          <p className="mt-3 text-sm sm:text-base text-stone-600 max-w-xl mx-auto leading-relaxed">
            {RECRUIT_CONFIG.pausedNotice}
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {filteredJobs.map((job) => (
            <article
              key={job.id}
              className="bg-white rounded-3xl border border-stone-200 p-7 flex flex-col justify-between shadow-[0_4px_20px_rgb(28,25,23,0.03)]"
            >
              <div>
                <div className="flex flex-wrap items-center gap-2 text-xs font-bold text-stone-500">
                  <span className="text-emerald-700">{job.status}</span>
                  <span aria-hidden="true">·</span>
                  <span>{job.employmentType}</span>
                  <span aria-hidden="true">·</span>
                  <span>{job.category}</span>
                </div>

                <h2 className="mt-2 font-display text-xl font-bold text-stone-900">
                  {job.title}
                </h2>

                <p className="mt-3 text-sm text-stone-600 leading-relaxed">
                  {job.description}
                </p>

                <dl className="mt-5 pt-5 border-t border-stone-100 space-y-2.5 text-sm">
                  <div className="flex items-start gap-2.5">
                    <Clock
                      className="w-4 h-4 text-amber-600 mt-0.5 shrink-0"
                      aria-hidden="true"
                    />
                    <div>
                      <dt className="sr-only">勤務時間</dt>
                      <dd className="text-stone-800 font-medium">{job.hours}</dd>
                    </div>
                  </div>
                  <div className="flex items-start gap-2.5">
                    <MapPin
                      className="w-4 h-4 text-amber-600 mt-0.5 shrink-0"
                      aria-hidden="true"
                    />
                    <div>
                      <dt className="sr-only">勤務地</dt>
                      <dd className="text-stone-700">{job.location}</dd>
                    </div>
                  </div>
                </dl>
              </div>

              <div className="mt-5 pt-4 border-t border-stone-100">
                <p className="text-xs font-bold text-stone-500">応募条件・歓迎</p>
                <p className="mt-1 text-sm text-stone-700">{job.requirements}</p>
              </div>
            </article>
          ))}
        </div>
      )}

      {/* Phone-based Application Callout (No resume upload / web form) */}
      <div className="mt-8 bg-amber-50 rounded-3xl border border-amber-200 p-7 sm:p-9 flex flex-col md:flex-row md:items-center justify-between gap-6">
        <div>
          <p className="text-sm font-bold text-amber-800">応募方法・職場見学</p>
          <h2 className="mt-1 font-display text-xl sm:text-2xl font-bold text-stone-900">
            まずはお電話にてお気軽にご連絡ください
          </h2>
          <p className="mt-2 text-sm text-stone-700 max-w-2xl leading-relaxed">
            {RECRUIT_CONFIG.applicationNote}
          </p>
        </div>

        <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3 shrink-0">
          {OFFICE_INFO.phone && (
            <a
              href={`tel:${OFFICE_INFO.phone}`}
              className="inline-flex items-center justify-center gap-2.5 px-6 py-3.5 rounded-2xl bg-amber-500 hover:bg-amber-600 text-stone-950 font-num font-bold text-base transition-colors whitespace-nowrap"
            >
              <Phone className="w-4 h-4 shrink-0" aria-hidden="true" />
              <span>{OFFICE_INFO.phone}</span>
            </a>
          )}
          <button
            type="button"
            onClick={() => onNavigate('contact')}
            className="inline-flex items-center justify-center px-5 py-3.5 rounded-2xl bg-amber-500 hover:bg-amber-600 text-stone-950 font-display font-bold text-sm transition-colors whitespace-nowrap cursor-pointer"
          >
            お問い合わせ案内を見る
          </button>
        </div>
      </div>
    </section>
  );
}
