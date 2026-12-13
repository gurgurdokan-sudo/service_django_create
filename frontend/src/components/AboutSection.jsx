import { ArrowRight, Check } from 'lucide-react';
import { SERVICE_DETAILS, USAGE_STEPS } from '../data/facilityData';
import { Hero } from './Hero';

export function AboutSection({ onNavigate }) {
  return (
    <div id="section-about">
      <Hero onNavigate={onNavigate} />

      {/* Section 1: 施設の方針とサービス内容 (Asymmetric Bento Grid) */}
      <section aria-labelledby="about-services-heading" className="py-10">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-7">
          <div>
            <p className="text-sm font-bold text-amber-700">施設について</p>
            <h2
              id="about-services-heading"
              className="mt-1 font-display text-2xl sm:text-3xl font-black text-stone-900 text-balance"
            >
              民の家（たみのいえ）の暮らしとサポート
            </h2>
          </div>
          <p className="text-sm text-stone-600 max-w-md">
            ご本人様もご家族も、そして地域のケアマネジャー様も安心してつながれる場所を目指しています。
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Featured wider philosophy card */}
          <div className="lg:col-span-2 bg-amber-50/80 rounded-3xl border border-amber-200/90 p-7 sm:p-9 flex flex-col justify-between">
            <div>
              <span className="font-num text-sm font-bold text-amber-700">
                大切にする想い
              </span>
              <h3 className="mt-2 font-display text-xl sm:text-2xl font-bold text-stone-900 text-balance">
                「できること」を活かし、いつもの暮らしを続けるお手伝い
              </h3>
              <p className="mt-4 text-base text-stone-700 leading-relaxed">
                民の家では、決まりきった一日のスケジュールを押しつけることはしません。
                朝の挨拶とお茶から始まり、おしゃべりを楽しんだり、季節の飾りを一緒に作ったり、時には畳の上でゆっくり休んだり。
                ご自宅の延長のようにくつろげる環境で、お一人おひとりの「やりたい」「できる」を大切に支えます。
              </p>
            </div>

            <div className="mt-7 pt-5 border-t border-amber-200/70 flex flex-wrap gap-6 text-sm font-medium text-stone-800">
              <span>家庭的なケア空間</span>
              <span aria-hidden="true" className="text-amber-500">·</span>
              <span>送迎サービス対応</span>
              <span aria-hidden="true" className="text-amber-500">·</span>
              <span>施設内での手づくり昼食</span>
            </div>
          </div>

          {/* Right complementary card: Quick jump */}
          <div className="bg-emerald-50/75 rounded-3xl border border-emerald-200 p-7 sm:p-8 flex flex-col justify-between">
            <div>
              <p className="text-sm font-bold text-emerald-800">
                写真で雰囲気を見る
              </p>
              <h3 className="mt-2 font-display text-xl font-bold text-stone-900">
                室内・お庭・お食事の様子を公開中です
              </h3>
              <p className="mt-3 text-sm text-stone-700 leading-relaxed">
                プライバシーに配慮し、承認済みの公開用写真のみをスライダーでご覧いただけます。
              </p>
            </div>

            <div className="mt-6">
              <button
                type="button"
                onClick={() => onNavigate('gallery')}
                className="w-full inline-flex items-center justify-center gap-2 px-5 py-3 rounded-2xl bg-emerald-700 hover:bg-emerald-800 text-white font-display font-bold text-sm transition-colors whitespace-nowrap cursor-pointer"
              >
                <span>写真スライダーへ</span>
                <ArrowRight className="w-4 h-4 shrink-0" aria-hidden="true" />
              </button>
            </div>
          </div>

          {/* 3 Service cards */}
          {SERVICE_DETAILS.map((service) => (
            <div
              key={service.number}
              className="bg-white rounded-3xl border border-stone-200 p-7 flex flex-col justify-between"
            >
              <div>
                <span className="font-num text-sm font-bold text-amber-600">
                  {service.number}.
                </span>
                <h3 className="mt-1.5 font-display text-lg font-bold text-stone-900">
                  {service.title}
                </h3>
                <p className="mt-3 text-sm text-stone-600 leading-relaxed">
                  {service.summary}
                </p>
              </div>

              <ul className="mt-6 pt-5 border-t border-stone-100 space-y-2.5">
                {service.points.map((point) => (
                  <li
                    key={point}
                    className="flex items-start gap-2.5 text-sm text-stone-700"
                  >
                    <Check
                      className="w-4 h-4 text-emerald-600 mt-0.5 shrink-0"
                      aria-hidden="true"
                    />
                    <span>{point}</span>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </section>

      {/* Section 2: ご利用案内（対象・利用までの流れ） */}
      <section aria-labelledby="usage-guide-heading" className="py-10">
        <div className="bg-white rounded-3xl border border-stone-200 p-7 sm:p-10">
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 pb-7 border-b border-stone-100">
            <div>
              <p className="text-sm font-bold text-sky-700">ご利用案内</p>
              <h2
                id="usage-guide-heading"
                className="mt-1 font-display text-2xl sm:text-3xl font-black text-stone-900 text-balance"
              >
                見学からご利用開始までの流れ
              </h2>
            </div>
            <p className="text-sm text-stone-600">
              対象条件やご利用手続きの詳細は、見学またはご相談時に丁寧にご案内いたします。
            </p>
          </div>

          <div className="mt-8 grid grid-cols-1 md:grid-cols-3 gap-6">
            {USAGE_STEPS.map((item) => (
              <div
                key={item.step}
                className="rounded-2xl bg-[#FAFAF7] border border-stone-200/80 p-6"
              >
                <div className="inline-flex items-center justify-center w-10 h-10 rounded-xl bg-amber-400 text-stone-950 font-num font-bold text-base">
                  {item.step}
                </div>
                <h3 className="mt-4 font-display text-lg font-bold text-stone-900">
                  {item.title}
                </h3>
                <p className="mt-2 text-sm text-stone-600 leading-relaxed">
                  {item.detail}
                </p>
              </div>
            ))}
          </div>

          <div className="mt-8 pt-6 border-t border-stone-100 flex flex-wrap items-center justify-between gap-4">
            <p className="text-sm text-stone-600">
              空き状況や体験利用の日程については、事業所情報またはお問い合わせよりお気軽にご連絡ください。
            </p>
            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={() => onNavigate('office')}
                className="px-4 py-2.5 rounded-xl border border-stone-300 bg-white hover:bg-stone-50 text-sm font-bold text-stone-800 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
              >
                事業所情報を見る
              </button>
              <button
                type="button"
                onClick={() => onNavigate('recruit')}
                className="px-4 py-2.5 rounded-xl border border-stone-300 bg-white hover:bg-stone-50 text-sm font-bold text-stone-800 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
              >
                スタッフ募集を見る
              </button>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}

