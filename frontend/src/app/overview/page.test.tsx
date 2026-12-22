import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import Home from './page';

describe('dashboard shell accessibility', () => {
  afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

  it('labels the navigation landmark and makes the main landmark a skip-link target', () => {
    vi.stubGlobal('fetch', vi.fn().mockReturnValue(new Promise(() => undefined)));
    render(<Home />);
    expect(screen.getByRole('navigation', { name: 'Primary navigation' })).toBeInTheDocument();
    expect(screen.getByRole('main')).toHaveAttribute('tabindex', '-1');
  });
});
