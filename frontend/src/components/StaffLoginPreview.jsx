import { ArrowLeft, Lock } from 'lucide-react';

export function StaffLoginPreview() {
  return (
    <div className="min-h-screen bg-[#FAFAF7] flex items-center justify-center px-4 py-12">
      <div className="max-w-md w-full bg-white rounded-3xl border border-stone-200 p-8 shadow-[0_8px_30px_rgb(28,25,23,0.05)]">
        <div className="w-12 h-12 rounded-2xl bg-emerald-100 text-emerald-700 flex items-center justify-center">
          <Lock className="w-6 h-6" aria-hidden="true" />
        </div>
        <h1 className="mt-5 font-display text-2xl font-bold text-stone-900">
          スタッフログイン画面（/login/）
        </h1>
        <p className="mt-3 text-sm text-stone-600 leading-relaxed">
          本番環境（Django）では、このURLから既存の業務用ログイン画面へ移動します。
          一般向けの施設紹介ページからは、日報や利用者情報などの非公開業務画面にはアクセスできない構成になっています。
        </p>

        <div className="mt-7 pt-5 border-t border-stone-100">
          <a
            href="/"
            className="inline-flex items-center justify-center gap-2 w-full px-5 py-3 rounded-2xl bg-amber-500 hover:bg-amber-600 text-stone-950 font-display font-bold text-sm transition-colors"
          >
            <ArrowLeft className="w-4 h-4 shrink-0" aria-hidden="true" />
            <span>施設紹介ホームページ（/）へ戻る</span>
          </a>
        </div>
      </div>
    </div>
  );
}
