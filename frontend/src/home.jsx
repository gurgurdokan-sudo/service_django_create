import { createRoot } from 'react-dom/client';
import App from './APP.jsx';
import './index.css';
const dataElement = document.getElementById('facility-data');

let publicSiteData = null;

try {
  if (dataElement) {
    publicSiteData = JSON.parse(dataElement.textContent);
  }
} catch {
  console.error('公開用データを読み取れませんでした');
}

if (!publicSiteData?.officeInfo) {
  // 固定の別事業所データにはフォールバックしない
  document.getElementById('root').textContent =
    '事業所情報を表示できません。';
} else {
  createRoot(document.getElementById('root')).render(
    <App publicSiteData={publicSiteData} />
  );
}