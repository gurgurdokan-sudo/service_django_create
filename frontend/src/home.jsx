import { createRoot } from 'react-dom/client';
import App from './APP.jsx';
import './index.css';

const root = document.getElementById('root');

if (root) {
  createRoot(root).render(<App />);
}
