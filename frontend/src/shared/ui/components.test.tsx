import { useState } from 'react';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { Heart } from 'lucide-react';
import { Button, IconButton } from './Button';
import { Input } from './Input';
import { Tabs } from './Tabs';
import { Modal, Drawer, BottomSheet } from './Overlay';
import { Dropdown } from './Dropdown';
import { Tooltip } from './Tooltip';
import { Toast } from './Toast';
import { ErrorState, StatusIndicator } from './Feedback';

describe('shared interaction foundations', () => {
  it('labels icon actions and prevents disabled actions', async () => {
    const click = vi.fn();
    render(
      <>
        <IconButton icon={Heart} label="Like track" onClick={click} />
        <Button disabled onClick={click}>
          Unavailable
        </Button>
      </>,
    );
    const user = userEvent.setup();
    await user.click(screen.getByRole('button', { name: 'Like track' }));
    await user.click(screen.getByText('Unavailable'));
    expect(click).toHaveBeenCalledTimes(1);
  });
  it('connects field errors to their input', () => {
    render(<Input label="Title" error="Enter a title" />);
    expect(
      screen.getByRole('textbox', { name: 'Title' }),
    ).toHaveAccessibleDescription('Enter a title');
    expect(screen.getByRole('textbox')).toHaveAttribute('aria-invalid', 'true');
  });
  it('supports arrow, Home and End navigation across tabs', async () => {
    function Harness() {
      const [value, setValue] = useState('all');
      return (
        <Tabs
          label="Content"
          items={[
            { id: 'all', label: 'All' },
            { id: 'music', label: 'Music' },
          ]}
          value={value}
          onChange={setValue}
        >
          {value}
        </Tabs>
      );
    }
    render(<Harness />);
    const user = userEvent.setup();
    await user.tab();
    await user.keyboard('{ArrowRight}');
    expect(screen.getByRole('tab', { name: 'Music' })).toHaveFocus();
    expect(screen.getByRole('tabpanel')).toHaveTextContent('music');
    await user.keyboard('{Home}');
    expect(screen.getByRole('tab', { name: 'All' })).toHaveAttribute(
      'aria-selected',
      'true',
    );
    await user.keyboard('{End}');
    expect(screen.getByRole('tab', { name: 'Music' })).toHaveAttribute(
      'aria-selected',
      'true',
    );
  });
  it.each([Modal, Drawer, BottomSheet])(
    'offers a labeled, dismissible presentation',
    async (Overlay) => {
      const onClose = vi.fn();
      render(
        <Overlay title="Sample panel" open onClose={onClose}>
          <p>Panel content</p>
        </Overlay>,
      );
      expect(
        screen.getByRole('dialog', { name: 'Sample panel' }),
      ).toBeVisible();
      await userEvent.click(
        screen.getByRole('button', { name: 'Close Sample panel' }),
      );
      expect(onClose).toHaveBeenCalled();
    },
  );
  it('handles keyboard dropdown selection and returns focus', async () => {
    const selected = vi.fn();
    render(
      <Dropdown
        label="Options"
        items={[
          { label: 'First', onSelect: selected },
          { label: 'Second', onSelect: selected },
        ]}
      />,
    );
    const user = userEvent.setup();
    await user.tab();
    await user.keyboard('{ArrowDown}');
    expect(screen.getByRole('menuitem', { name: 'First' })).toHaveFocus();
    await user.keyboard('{ArrowDown}{Enter}');
    expect(selected).toHaveBeenCalledOnce();
    expect(screen.queryByRole('menu')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Options' })).toHaveFocus();
  });
  it('describes focused controls with dismissible tooltips', async () => {
    render(
      <Tooltip text="Keep this track">
        <IconButton icon={Heart} label="Like" />
      </Tooltip>,
    );
    const user = userEvent.setup();
    await user.tab();
    expect(screen.getByRole('button')).toHaveAccessibleDescription(
      'Keep this track',
    );
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
  });
  it('announces toasts and exposes dismissal', async () => {
    const dismiss = vi.fn();
    render(<Toast message="Saved" onDismiss={dismiss} />);
    expect(screen.getByRole('status')).toHaveTextContent('Saved');
    await userEvent.click(screen.getByLabelText('Dismiss notification'));
    expect(dismiss).toHaveBeenCalledOnce();
  });
  it('provides text for statuses and retryable errors', async () => {
    const retry = vi.fn();
    render(
      <>
        <StatusIndicator status="failed" />
        <ErrorState onRetry={retry} />
      </>,
    );
    expect(screen.getByText('Failed')).toBeVisible();
    await userEvent.click(
      within(screen.getByRole('alert')).getByRole('button'),
    );
    expect(retry).toHaveBeenCalledOnce();
  });
});
