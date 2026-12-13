import { NAV_ITEMS, OFFICE_INFO } from '../data/facilityData';

export function Footer({ onSelectSection }) {
  return (
    <footer className="mt-12 border-t border-stone-200 bg-white">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 py-10">
        <div className="flex flex-col md:flex-row md:items-start justify-between gap-8">
          {/* Brand & Confirmed Public Info */}
          <div>
            <p className="font-display text-xl font-black text-stone-900">
              民の家
            </p>
            <p className="mt-2 text-sm text-stone-600">{OFFICE_INFO.name}</p>
            {(OFFICE_INFO.postalCode || OFFICE_INFO.address) && (
              <p className="mt-1 text-sm text-stone-500">
                {`${OFFICE_INFO.postalCode} ${OFFICE_INFO.address}`.trim()}
              </p>
            )}
            {OFFICE_INFO.phone && (
              <p className="mt-1 font-num text-sm text-stone-600">
                TEL: {OFFICE_INFO.phone}
                {OFFICE_INFO.phoneHours ? `（${OFFICE_INFO.phoneHours}）` : ''}
              </p>
            )}
          </div>

          {/* Navigation Mirror & Staff Login */}
          <div className="flex flex-wrap items-center gap-x-6 gap-y-3 text-sm">
            {NAV_ITEMS.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectSection(item.id)}
                className="font-medium text-stone-600 hover:text-amber-700 transition-colors whitespace-nowrap cursor-pointer"
              >
                {item.label}
              </button>
            ))}
            <a
              href="/login/"
              className="font-bold text-emerald-700 hover:text-emerald-800 transition-colors whitespace-nowrap"
            >
              スタッフログイン
            </a>
          </div>
        </div>

        <div className="mt-8 pt-6 border-t border-stone-100 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs text-stone-500">
          <p>© {new Date().getFullYear()} 民の家（Taminoie）. All rights reserved.</p>
          <p>公開専用ページ · 日報や利用者情報は掲載しておりません</p>
        </div>
      </div>
    </footer>
  );
}
