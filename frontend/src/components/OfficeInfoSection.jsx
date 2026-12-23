import { ExternalLink, MapPin, Phone } from 'lucide-react';
// import { OFFICE_INFO } from '../data/facilityData';

const PENDING_LABEL = '公開前確認中（正式公開時に記載します）';

export function OfficeInfoSection({ onNavigate, officeInfo = {} }) {
  const OFFICE_INFO = officeInfo;
  const fullAddress =
    [OFFICE_INFO.postalCode, OFFICE_INFO.address]
      .filter(Boolean)
      .join(' ') || PENDING_LABEL;
  const rows = [
    { label: '事業所名', value: OFFICE_INFO.name },
    { label: '提供サービス', value: OFFICE_INFO.serviceType || PENDING_LABEL },
    { label: '所在地', value: fullAddress },
    {
      label: '電話番号',
      value: OFFICE_INFO.phone || PENDING_LABEL,
      isNum: Boolean(OFFICE_INFO.phone),
    },
    { label: '営業日', value: OFFICE_INFO.businessDays || PENDING_LABEL },
    {
      label: '営業時間',
      value: OFFICE_INFO.businessHours || PENDING_LABEL,
      isNum: Boolean(OFFICE_INFO.businessHours),
    },
    { label: '休業日', value: OFFICE_INFO.holidays || PENDING_LABEL },
    { label: 'アクセス', value: OFFICE_INFO.access || PENDING_LABEL },
  ];

  return (
    <section
      id="section-office"
      aria-labelledby="office-heading"
      className="py-8 sm:py-12"
    >
      <div className="mb-8">
        <p className="text-sm font-bold text-amber-700">事業所情報</p>
        <h1
          id="office-heading"
          className="mt-1 font-display text-3xl sm:text-4xl font-black text-stone-900 text-balance"
        >
          事業所の概要・アクセス
        </h1>
        <p className="mt-2 text-base text-stone-600 max-w-2xl">
          ご利用を検討中のご家族様、ならびにケアマネジャー様・関係機関の方向けの基本情報です。
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* Main Specification Table */}
        <div className="lg:col-span-7 bg-white rounded-3xl border border-stone-200 overflow-hidden shadow-[0_8px_30px_rgb(28,25,23,0.04)]">
          <dl className="divide-y divide-stone-100">
            {rows.map((row) => (
              <div
                key={row.label}
                className="px-6 py-4 sm:px-8 sm:py-5 grid grid-cols-1 sm:grid-cols-3 gap-1.5 sm:gap-4"
              >
                <dt className="text-sm font-bold text-stone-500">
                  {row.label}
                </dt>
                <dd
                  className={`sm:col-span-2 text-sm sm:text-base ${
                    row.value === PENDING_LABEL
                      ? 'text-stone-500'
                      : 'text-stone-900'
                  } ${row.isNum ? 'font-num font-semibold' : ''}`}
                >
                  {row.value}
                </dd>
              </div>
            ))}
          </dl>
        </div>

        {/* Map Link & Care Manager Box */}
        <div className="lg:col-span-5 space-y-6">
          <div className="bg-white rounded-3xl border border-stone-200 p-6 sm:p-7">
            <div className="flex items-center justify-between gap-4 mb-3">
              <h2 className="font-display text-lg font-bold text-stone-900">
                アクセス・地図のご案内
              </h2>
              <span className="text-xs font-bold text-emerald-700">
                事前確認済み情報を掲載
              </span>
            </div>

            <p className="text-sm text-stone-600 leading-relaxed">
              詳細な所在地とアクセス方法・地図リンクは、事業所情報の正式確認後にこちらへ掲載いたします。
              見学の際の道案内や送迎対応エリアについては、お電話にて直接ご案内可能です。
            </p>

            {OFFICE_INFO.mapUrl ? (
              <div className="mt-5">
                <a
                  href={OFFICE_INFO.mapUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="w-full inline-flex items-center justify-center gap-2 px-4 py-3 rounded-xl bg-amber-500 hover:bg-amber-600 text-stone-950 font-bold text-sm transition-colors whitespace-nowrap"
                >
                  <MapPin className="w-4 h-4 shrink-0" aria-hidden="true" />
                  <span>地図アプリで場所を確認する</span>
                  <ExternalLink className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                </a>
              </div>
            ) : (
              <div className="mt-5 rounded-xl bg-[#FAFAF7] border border-stone-200 px-4 py-3 text-xs font-medium text-stone-600">
                地図リンクは正式な所在地を設定すると自動で有効になります。
              </div>
            )}
          </div>

          {/* Care Manager & Family Callout */}
          <div className="bg-amber-50/85 rounded-3xl border border-amber-200 p-6 sm:p-7">
            <h2 className="font-display text-lg font-bold text-stone-900">
              ケアマネジャー・関係者の皆様へ
            </h2>
            <p className="mt-2.5 text-sm text-stone-700 leading-relaxed">
              {OFFICE_INFO.careManagerNote}
            </p>
            <div className="mt-5 pt-4 border-t border-amber-200/80 flex flex-wrap items-center justify-between gap-3">
              {OFFICE_INFO.phone ? (
                <a
                  href={`tel:${OFFICE_INFO.phone}`}
                  className="inline-flex items-center gap-2 font-num text-lg font-bold text-stone-900 hover:text-amber-700 transition-colors"
                >
                  <Phone className="w-4 h-4 text-amber-700 shrink-0" aria-hidden="true" />
                  <span>{OFFICE_INFO.phone}</span>
                </a>
              ) : (
                <span className="text-xs font-bold text-stone-600">
                  電話番号：公開準備中
                </span>
              )}
              <button
                type="button"
                onClick={() => onNavigate('contact')}
                className="px-4 py-2 rounded-xl bg-white border border-amber-300 hover:bg-amber-100 text-sm font-bold text-stone-900 transition-colors whitespace-nowrap cursor-pointer"
              >
                お問い合わせ案内へ
              </button>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
