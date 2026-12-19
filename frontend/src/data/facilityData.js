import heroLivingImg from '../assets/images/hero_taminoie_living_1796873289190.jpg';
import exteriorGardenImg from '../assets/images/facility_exterior_garden_1796873289894.jpg';
import recreationCraftImg from '../assets/images/facility_recreation_craft_1796873289602.jpg';
import lunchMealImg from '../assets/images/facility_lunch_meal_1796873290793.jpg';
import teaLoungeImg from '../assets/images/facility_tea_lounge_1796873291193.jpg';

/**
 * 公開ホームページ用データ設定（JSX / JS 初期版）
 * -----------------------------------------------------------------------------
 * - 既存の Office や日報（Entry）モデルを直接公開せず、承認済みの公開項目のみを定義します。
 * - 公開前に「要確認」の項目（電話番号・所在地・営業時間・求人詳細など）を
 *   実際の情報へ差し替えてください。
 * - 写真の掲載中止や募集終了時は、各データの isPublished / isHiringActive を
 *   false に変更することで即座に非表示・受付停止へ切り替えられます。
 */

export const NAV_ITEMS = [
  { id: 'about', label: '施設紹介' },
  { id: 'gallery', label: '施設の様子' },
  { id: 'office', label: '事業所情報' },
  { id: 'recruit', label: 'スタッフ募集' },
  { id: 'contact', label: 'お問い合わせ' },
];

export const HERO_PHOTO = {
  src: heroLivingImg, // 変数名も heroExteriorImg などに変えるとより分かりやすいです
  alt: '「民の家」の看板が迎える、施設の外観',
  captionTitle: '民の家の外観',
  captionSubtitle: 'みんなが気軽に集う場所「民の家」',
};

/**
 * 承認済みの公開用写真リスト
 * 掲載を停止したい写真は `isPublished: false` に変更してください。
 */
export const PUBLIC_PHOTOS = [
  {
    id: 'living',
    isPublished: true,
    src: heroLivingImg,
    alt: '木のぬくもりを感じる広々としたリビングと窓から見えるお庭',
    category: '室内空間',
    title: '陽だまりのリビングスペース',
    caption: '大きな窓から四季折々の庭の緑が望める、木の香りあふれる共有リビングです。',
  },
  {
    id: 'exterior',
    isPublished: true,
    src: exteriorGardenImg,
    alt: '季節の花々が咲く民の家の木造玄関アプローチとスロープ',
    category: '外観・お庭',
    title: '季節の花がお迎えする玄関',
    caption: '車椅子や歩行器でも安心なゆるやかなアプローチ。地域の住宅街になじむ温かな外観です。',
  },
  {
    id: 'craft',
    isPublished: true,
    src: recreationCraftImg,
    alt: '色とりどりの折り紙や季節の飾りが並んだ創作テーブル',
    category: '日々の活動',
    title: '手づくり創作・レクリエーション',
    caption: '折り紙や塗り絵、季節の飾りづくりなど、お一人おひとりのペースで楽しめる時間を大切にしています。',
  },
  {
    id: 'meal',
    isPublished: true,
    src: lunchMealImg,
    alt: '焼き魚や煮物、お味噌汁など彩り豊かな手づくりの昼食膳',
    category: 'お食事',
    title: '施設内の台所でつくる温かい昼食',
    caption: '旬の食材を取り入れた家庭的な献立を毎日手づくり。食べやすさや体調にもきめ細かく配慮しています。',
  },
  {
    id: 'lounge',
    isPublished: true,
    src: teaLoungeImg,
    alt: '午後の柔らかな光が入る和室くつろぎコーナーと緑茶の急須',
    category: 'くつろぎ',
    title: 'ほっと一息つける和のくつろぎ空間',
    caption: '午後のティータイムやお昼寝など、ご自宅のリビングのようにゆったりと過ごせる畳コーナーです。',
  },
];

export const FACILITY_HIGHLIGHTS = [
  {
    number: '01',
    title: '家庭的な雰囲気',
    description: 'まるで親戚の家に遊びに来たような、落ち着いて話せるアットホームな空間です。',
  },
  {
    number: '02',
    title: 'その方のペースを大切に',
    description: '決められたスケジュールに合わせるのではなく、その日の気分や体調に寄り添います。',
  },
  {
    number: '03',
    title: 'できたての温かい食事',
    description: '季節の彩りを大切にした手づくり料理で、毎日の楽しみと栄養をしっかり支えます。',
  },
  {
    number: '04',
    title: 'ご家族・地域との連携',
    description: 'ケアマネジャー様やご家族とこまめに情報を共有し、在宅生活の安心をつなぎます。',
  },
];

export const SERVICE_DETAILS = [
  {
    number: '01',
    title: '日中の暮らしと身体ケア',
    summary: 'バイタルチェックから入浴・食事のサポートまで、お一人おひとりの尊厳とリズムを守りながら安全にお手伝いします。',
    points: ['ご自宅までの送迎サービス', '体調に合わせた個別の入浴ケア', '無理のない生活リハビリ・体操'],
  },
  {
    number: '02',
    title: '選べる過ごし方・創作活動',
    summary: '季節の手芸、園芸、おしゃべり、和室での休息など、その方が心地よいと感じる過ごし方を自由に選べます。',
    points: ['季節の工作や折り紙プログラム', 'お庭の花や野菜の水やり', '少人数での語らいとお茶の時間'],
  },
  {
    number: '03',
    title: 'ご家族・ケアマネジャー様への連携',
    summary: 'ご利用中のご様子や体調の変化を丁寧に記録し、ご家族や担当ケアマネジャー様へわかりやすくご報告します。',
    points: ['ご見学・体験利用のご相談受付', 'ケアプランに沿った柔軟な調整', '介護に関する日常相談の対応'],
  },
];

export const USAGE_STEPS = [
  {
    step: '01',
    title: 'お電話・窓口にてご相談',
    detail: 'まずはお気軽にお問い合わせください。担当のケアマネジャー様を通じてのご相談も承っています。',
  },
  {
    step: '02',
    title: '施設のご見学・体験',
    detail: '実際の空間や雰囲気をご覧いただけます。ご本人様とご家族様ご一緒の見学も歓迎です。',
  },
  {
    step: '03',
    title: 'ご契約・ご利用スタート',
    detail: 'ケアプランとご利用曜日を調整し、送迎時間や配慮事項を確認したうえでスタートします。',
  },
];

/**
 * 事業所情報（公開前に実際の事業所情報へ差し替えてください）
 * - 未設定（空文字）の項目は「公開前確認中」の案内表示になり、ダミー番号の誤発信を防ぎます。
 */
// 運営法人: 株式会社NCB（2010年10月1日開設）／定員: 8名／FAX: 048-487-7006
export const OFFICE_INFO = {
  name: '民の家（たみのいえ）',
  serviceType: '地域密着型通所介護',
  operator: '株式会社NCB',
  openedAt: '2010年10月1日',
  capacity: '8名',
  postalCode: '352-0014',
  address: '埼玉県新座市栄5-1-10',
  phone: '048-482-1877',
  fax: '048-487-7006',
  phoneHours: '月〜土曜 9:00〜18:00',
  businessDays: '月〜土曜',
  businessHours: '9:00〜18:00（延長可）',
  holidays: '日曜定休（年末年始・夏期休暇・祝日等は休みあり）',
  access: '「大泉学園駅」「朝霞駅」より西武バス「都民農園」下車 徒歩約7分',
  careManagerNote:
    '空き状況の確認やご見学・体験利用のご相談は、お電話にて随時承っております。受け入れ可能な曜日や送迎エリアについてもご相談ください。',
};

/**
 * スタッフ募集設定
 * - 募集を停止する場合は `isHiringActive: false` にしてください。
 * - 各求人も `isPublished: false` で個別に非公開へ切り替えられます。
 */
export const FACILITY_INFO = {
  address: `〒${OFFICE_INFO.postalCode} ${OFFICE_INFO.address}`,
  telFax: `TEL: ${OFFICE_INFO.phone} / FAX: ${OFFICE_INFO.fax}`,
  operator: `${OFFICE_INFO.operator}（${OFFICE_INFO.openedAt}開設）`,
  capacity: OFFICE_INFO.capacity,
  hours: `${OFFICE_INFO.businessDays} ${OFFICE_INFO.businessHours}`,
  access: OFFICE_INFO.access,
};
export const RECRUIT_CONFIG = {
  isHiringActive: true,
  pausedNotice: '現在、新規のスタッフ募集は一時休止しております。募集再開時はこちらのページでお知らせいたします。',
  applicationNote:
    'ご応募・施設見学は、事業所のお電話窓口にて受け付けております。履歴書等の個人情報はWeb上ではお預かりしておりません。',
};

export const RECRUIT_JOBS = [
  {
    id: 'care-staff',
    isPublished: true,
    category: '介護スタッフ',
    title: '介護スタッフ（パート）',
    employmentType: ' パート（正式条件は面談にて）',
    status: '募集中',
    hours: '勤務時間帯・日数は応相談',
    location: '民の家',
    description:
      '食事・入浴・レクリエーションのサポートや見守りなど、ご利用者様お一人おひとりの暮らしに寄り添うお仕事です。',
    requirements: '未経験・ブランクのある方もご相談ください',
  },
  {
    id: 'counselor',
    isPublished: true,
    category: '生活相談員',
    title: '生活相談員',
    employmentType: '雇用形態は応相談',
    status: '募集中',
    hours: '勤務時間帯・日数は応相談',
    location: '民の家',
    description:
      'ご利用者様やご家族からのご相談対応、見学のご案内、ケアマネジャー様との連絡調整などを担います。',
    requirements: '生活相談員要件を満たす資格をお持ちの方',
  },
  {
    id: 'nurse',
    isPublished: true,
    category: '看護・機能訓練',
    title: '看護スタッフ・機能訓練担当',
    employmentType: 'パート',
    status: '募集中',
    hours: '勤務時間帯・日数は応相談',
    location: '民の家',
    description:
      '朝のバイタルチェック、服薬確認、日常動作を保つための無理のない機能訓練のサポートを行います。',
    requirements: '看護師または准看護師資格をお持ちの方',
  },
];
