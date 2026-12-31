export interface ShortcutHandlers {
  goHome: () => void;
  focusSearch: () => void;
  escape: () => void;
  prevHymn: () => void;
  nextHymn: () => void;
  cycleViewMode: () => void;
  setViewMode: (mode: 'score' | 'chords' | 'lyrics') => void;
  toggleDark: () => void;
  toggleFullscreen: () => void;
  zoomIn: () => void;
  zoomOut: () => void;
  zoomReset: () => void;
  toggleHelp: () => void;
}

function isEditableTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  const tag = target.tagName;
  return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || target.isContentEditable;
}

export function attachGlobalShortcuts(handlers: ShortcutHandlers): () => void {
  const onKeyDown = (e: KeyboardEvent) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;

    if (e.key === 'Escape') {
      handlers.escape();
      return;
    }

    if (isEditableTarget(e.target)) {
      return;
    }

    switch (e.key) {
      case 'Home':
        e.preventDefault();
        handlers.goHome();
        break;
      case '/':
        e.preventDefault();
        handlers.focusSearch();
        break;
      case 'ArrowLeft':
        e.preventDefault();
        handlers.prevHymn();
        break;
      case 'ArrowRight':
        e.preventDefault();
        handlers.nextHymn();
        break;
      case 'c':
      case 'C':
        e.preventDefault();
        handlers.cycleViewMode();
        break;
      case '1':
        handlers.setViewMode('score');
        break;
      case '2':
        handlers.setViewMode('chords');
        break;
      case '3':
        handlers.setViewMode('lyrics');
        break;
      case 'd':
      case 'D':
        e.preventDefault();
        handlers.toggleDark();
        break;
      case 'f':
      case 'F':
        e.preventDefault();
        handlers.toggleFullscreen();
        break;
      case '+':
      case '=':
        e.preventDefault();
        handlers.zoomIn();
        break;
      case '-':
        e.preventDefault();
        handlers.zoomOut();
        break;
      case '0':
        e.preventDefault();
        handlers.zoomReset();
        break;
      case '?':
        e.preventDefault();
        handlers.toggleHelp();
        break;
    }
  };

  window.addEventListener('keydown', onKeyDown);
  return () => window.removeEventListener('keydown', onKeyDown);
}
