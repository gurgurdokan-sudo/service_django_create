import { Briefcase, Clock, HeartHandshake, Phone, ShieldCheck } from 'lucide-react';
import { OFFICE_INFO } from '../data/facilityData';

const CONSULTATION_GUIDES = [
  {
    icon: HeartHandshake,
    title: 'ご利用・施設見学のご相談',
    description:
      '「まずは雰囲気を見てみたい」「どんな過ごし方ができるか知りたい」といったご本人様・ご家族様からのご相談をお受けしています。',
    points: ['ご希望の見学日時', 'お住まいの地域（送迎の確認）', '気になっていることやご質問'],
  },
  {
    icon: Briefcase,
    title: 'ケアマネジャー様・採用応募のご連絡',
    description:
      '空き状況・体験利用の確認、ならびにスタッフ募集へのご応募や職場見学のご連絡も同じ窓口にて承っております。',
    points: ['ケアマネジャー様：希望曜日やご状況の概要', '応募をご希望の方：ご希望の職種とご都合の良い日時'],
  },
];

export function ContactSection() {
  return (
    <section
      id="section-contact"
      aria-labelledby="contact-heading"
      className="py-8 sm:py-12"
    >
      <div className="mb-8">
        <p className="text-sm font-bold text-amber-700">お問い合わせ</p>
        <h1
          id="contact-heading"
          className="mt-1 font-display text-3xl sm:text-4xl font-black text-stone-900 text-balance"
        >
          ご相談・施設見学・採用のお問い合わせ窓口
        </h1>
        <p className="mt-2 text-base text-stone-600 max-w-2xl leading-relaxed">
          初期版では個人情報の保護と確実なご案内のため、Webフォームではなくお電話窓口にて直接ご相談を承っております。
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* Left: Direct Phone Guidance Card */}
        <div className="lg:col-span-5 space-y-6">
          <div className="bg-emerald-50/85 rounded-3xl border border-emerald-200 p-7 sm:p-8 shadow-[0_8px_30px_rgb(28,25,23,0.04)]">
            <p className="text-sm font-bold text-emerald-800">
              お電話でのお問い合わせ先
            </p>

            {OFFICE_INFO.phone ? (
              <a
                href={`tel:${OFFICE_INFO.phone}`}
                className="mt-3 inline-flex items-center gap-3 font-num text-3xl font-bold text-stone-900 hover:text-emerald-800 transition-colors"
              >
                <Phone className="w-7 h-7 text-emerald-700 shrink-0" aria-hidden="true" />
                <span>{OFFICE_INFO.phone}</span>
              </a>
            ) : (
              <div className="mt-3 rounded-2xl bg-white border border-emerald-200 p-4">
                <p className="font-display text-base font-bold text-stone-900">
                  電話番号は公開前に正式設定されます
                </p>
                <p className="mt-1 text-xs text-stone-600">
                  公開設定時に実際の事業所電話番号へ差し替わります。
                </p>
              </div>
            )}

            <div className="mt-4 flex items-center gap-2 text-sm text-stone-700">
              <Clock className="w-4 h-4 text-emerald-700 shrink-0" aria-hidden="true" />
              <span className="font-medium">
                受付時間：{OFFICE_INFO.phoneHours || '事業所の営業日時に準じます'}
              </span>
            </div>

            <p className="mt-5 pt-5 border-t border-emerald-200/80 text-sm text-stone-700 leading-relaxed">
              送迎中やケア対応中ですぐに出られない場合がございます。折り返しご連絡いたしますので、留守番電話にお名前とご用件をお残しください。
            </p>
          </div>

          <div className="bg-white rounded-3xl border border-stone-200 p-6 sm:p-7 flex items-start gap-3">
            <ShieldCheck
              className="w-5 h-5 text-emerald-700 mt-0.5 shrink-0"
              aria-hidden="true"
            />
            <div>
              <h2 className="font-display text-base font-bold text-stone-900">
                個人情報保護への取り組み
              </h2>
              <p className="mt-1.5 text-sm text-stone-600 leading-relaxed">
                この公開ページからは、お名前や体調記録・履歴書などの個人情報を送信・保存しない設計になっています。
                詳しいご相談はお電話またはご見学時に安心してスタッフへお話しください。
              </p>
            </div>
          </div>
        </div>

        {/* Right: Clear Consultation Checklist Cards */}
        <div className="lg:col-span-7 space-y-6">
          {CONSULTATION_GUIDES.map((guide) => {
            const Icon = guide.icon;
            return (
              <div
                key={guide.title}
                className="bg-white rounded-3xl border border-stone-200 p-7 sm:p-8"
              >
                <div className="flex items-start gap-4">
                  <div className="w-11 h-11 rounded-2xl bg-amber-100 text-amber-800 flex items-center justify-center shrink-0">
                    <Icon className="w-5 h-5" aria-hidden="true" />
                  </div>
                  <div>
                    <h2 className="font-display text-xl font-bold text-stone-900">
                      {guide.title}
                    </h2>
                    <p className="mt-2 text-sm sm:text-base text-stone-600 leading-relaxed">
                      {guide.description}
                    </p>
                  </div>
                </div>

                <div className="mt-5 pt-5 border-t border-stone-100">
                  <p className="text-xs font-bold text-stone-500">
                    お電話の際にお伺いする主な内容
                  </p>
                  <ul className="mt-2.5 space-y-2 text-sm text-stone-700">
                    {guide.points.map((point) => (
                      <li key={point} className="flex items-center gap-2">
                        <span className="text-amber-600 font-bold" aria-hidden="true">
                          ·
                        </span>
                        <span>{point}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}