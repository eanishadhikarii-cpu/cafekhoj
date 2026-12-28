import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, waitFor } from '@testing-library/react';
import { TurnstileWidget } from '../components/common/TurnstileWidget';

describe('TurnstileWidget', () => {
  beforeEach(() => {
    vi.unstubAllEnvs();
    delete window.turnstile;
  });

  it('renders nothing when VITE_TURNSTILE_SITE_KEY is not configured', () => {
    vi.stubEnv('VITE_TURNSTILE_SITE_KEY', '');
    const onTokenChange = vi.fn();
    const { container } = render(
      <TurnstileWidget action="login" onTokenChange={onTokenChange} />
    );
    expect(container.firstChild).toBeNull();
  });

  it('mounts Turnstile widget and invokes token/expiry callbacks when site key is configured', async () => {
    vi.stubEnv('VITE_TURNSTILE_SITE_KEY', '1x00000000000000000000AA');
    let capturedCallbacks: any = null;
    window.turnstile = {
      render: vi.fn((_el, opts) => {
        capturedCallbacks = opts;
        return 'widget-1';
      }),
      reset: vi.fn(),
      remove: vi.fn(),
    };

    const onTokenChange = vi.fn();
    const { rerender } = render(
      <TurnstileWidget action="login" resetKey={0} onTokenChange={onTokenChange} />
    );

    await waitFor(() => {
      expect(window.turnstile?.render).toHaveBeenCalledTimes(1);
    });
    capturedCallbacks.callback('mock-turnstile-token');
    expect(onTokenChange).toHaveBeenCalledWith('mock-turnstile-token');

    capturedCallbacks['expired-callback']();
    expect(onTokenChange).toHaveBeenCalledWith('');

    rerender(<TurnstileWidget action="login" resetKey={1} onTokenChange={onTokenChange} />);
    expect(window.turnstile.reset).toHaveBeenCalledWith('widget-1');
  });
});
