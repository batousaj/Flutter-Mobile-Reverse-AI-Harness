import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './app/App';
import { HarnessProvider } from './app/HarnessContext';
import './styles/tokens.css';
import './styles/app.css';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <HarnessProvider>
      <App />
    </HarnessProvider>
  </StrictMode>,
);
