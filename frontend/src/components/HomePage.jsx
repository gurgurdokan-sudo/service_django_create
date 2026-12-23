import { useEffect, useState } from 'react';
import { AnimatePresence, motion } from 'motion/react';
import { NAV_ITEMS } from '../data/facilityData';
import { AboutSection } from './AboutSection';
import { ContactSection } from './ContactSection';
import { Footer } from './Footer';
import { Header } from './Header';
import { OfficeInfoSection } from './OfficeInfoSection';
import { PhotoSlider } from './PhotoSlider';
import { RecruitmentSection } from './RecruitmentSection';

const VALID_SECTIONS = new Set(NAV_ITEMS.map((item) => item.id));

function getInitialSection() {
  if (typeof window === 'undefined') {
    return 'about';
  }
  const hash = window.location.hash.replace('#', '');
  return VALID_SECTIONS.has(hash) ? hash : 'about';
}

export function HomePage({ publicSiteData }) {
  const [activeSection, setActiveSection] = useState(getInitialSection);

  useEffect(() => {
    const handleHashChange = () => {
      const hash = window.location.hash.replace('#', '');
      if (VALID_SECTIONS.has(hash)) {
        setActiveSection(hash);
      }
    };

    window.addEventListener('hashchange', handleHashChange);
    return () => window.removeEventListener('hashchange', handleHashChange);
  }, []);

  const handleSelectSection = (section) => {
    setActiveSection(section);
    if (window.location.hash !== `#${section}`) {
      window.history.replaceState(null, '', `#${section}`);
    }
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#FAFAF7] text-stone-900">
      <Header
        activeSection={activeSection}
        onSelectSection={handleSelectSection}
      />

      <main className="flex-1">
        <div className="max-w-6xl mx-auto px-4 sm:px-6">
          <AnimatePresence mode="wait">
            <motion.div
              key={activeSection}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.16, ease: [0.16, 1, 0.3, 1] }}
            >
              {activeSection === 'about' && (
                <AboutSection onNavigate={handleSelectSection} />
              )}
              {activeSection === 'gallery' && (
                <PhotoSlider onNavigate={handleSelectSection} />
              )}
              {activeSection === 'office' && (
                <OfficeInfoSection onNavigate={handleSelectSection} officeInfo={publicSiteData?.officeInfo}/>
              )}
              {activeSection === 'recruit' && (
                <RecruitmentSection onNavigate={handleSelectSection} />
              )}
              {activeSection === 'contact' && <ContactSection />}
            </motion.div>
          </AnimatePresence>
        </div>
      </main>

      <Footer onSelectSection={handleSelectSection} />
    </div>
  );
}

