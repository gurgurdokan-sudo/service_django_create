import { HomePage } from './components/HomePage';
import { StaffLoginPreview } from './components/StaffLoginPreview';

export default function App({ publicSiteData }) {
  const isLoginPreviewRoute =
    typeof window !== 'undefined' &&
    window.location.pathname.startsWith('/login');

  if (isLoginPreviewRoute) {
    return <StaffLoginPreview />;
  }

  return <HomePage publicSiteData={publicSiteData} />;
}