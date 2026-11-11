import { useState } from 'react';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { Action, IconAction } from './Action';
import { Field } from './Fields';
import { ActionMenu } from './ActionMenu';
import { SegmentedControl } from './SegmentedControl';
import { SurfaceDialog } from './SurfaceDialog';
import { Toast, BlankState, Status } from './Notice';

describe('shared component interactions', () => {
  it('labels icons and prevents unavailable actions', async () => {
    const run = vi.fn();
    render(
      <>
        <IconAction label="Favorite sample" symbol="heart" onClick={run} />
        <Action disabled onClick={run}>
          Not ready
        </Action>
      </>,
    );
    await userEvent.click(screen.getByLabelText('Favorite sample'));
    await userEvent.click(screen.getByText('Not ready'));
    expect(run).toHaveBeenCalledOnce();
  });
  it('associates labels, descriptions and validation state', () => {
    render(<Field label="Track title" invalid help="Please enter a title" />);
    const input = screen.getByLabelText('Track title');
    expect(input).toHaveAccessibleDescription('Please enter a title');
    expect(input).toHaveAttribute('aria-invalid', 'true');
  });
  it('selects tabs with arrows, Home and End', async () => {
    function Example() {
      const [value, select] = useState('All');
      return (
        <SegmentedControl
          label="Filter"
          choices={['All', 'Tracks', 'Artists']}
          selected={value}
          onSelect={select}
        >
          {value}
        </SegmentedControl>
      );
    }
    render(<Example />);
    const user = userEvent.setup();
    await user.tab();
    await user.keyboard('{ArrowRight}');
    expect(screen.getByRole('tab', { name: 'Tracks' })).toHaveFocus();
    expect(screen.getByRole('tabpanel')).toHaveTextContent('Tracks');
    await user.keyboard('{End}');
    expect(screen.getByRole('tab', { name: 'Artists' })).toHaveFocus();
    await user.keyboard('{Home}');
    expect(screen.getByRole('tab', { name: 'All' })).toHaveFocus();
  });
  it('supports keyboard menus and restores trigger focus', async () => {
    const run = vi.fn();
    render(
      <ActionMenu
        label="Options"
        options={[
          { label: 'First', run },
          { label: 'Second', run },
        ]}
      />,
    );
    const user = userEvent.setup();
    await user.tab();
    await user.keyboard('{ArrowDown}{ArrowDown}{Enter}');
    expect(run).toHaveBeenCalledOnce();
    expect(screen.queryByRole('menu')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Options' })).toHaveFocus();
  });
  it.each(['center', 'side', 'bottom'])(
    'provides an accessible %s presentation with a close action',
    async (placement) => {
      const dismiss = vi.fn();
      render(
        <SurfaceDialog
          visible
          placement={placement}
          heading="Example"
          dismiss={dismiss}
        >
          <p>Content</p>
        </SurfaceDialog>,
      );
      expect(screen.getByRole('dialog', { name: 'Example' })).toBeVisible();
      await userEvent.click(screen.getByLabelText('Close Example'));
      expect(dismiss).toHaveBeenCalledOnce();
    },
  );
  it('keeps status text independent of color and announces dismissible notices', async () => {
    const close = vi.fn();
    render(
      <>
        <Status state="ready" />
        <Toast onClose={close}>Saved</Toast>
      </>,
    );
    expect(screen.getByText('ready')).toBeInTheDocument();
    expect(screen.getByRole('status')).toHaveTextContent('Saved');
    await userEvent.click(screen.getByLabelText('Dismiss notice'));
    expect(close).toHaveBeenCalledOnce();
  });
  it('offers a safe retry from the error state', async () => {
    const retry = vi.fn();
    render(
      <BlankState error heading="Could not load" onRetry={retry}>
        Check your connection.
      </BlankState>,
    );
    expect(screen.getByRole('alert')).toHaveTextContent(
      'Check your connection',
    );
    await userEvent.click(screen.getByText('Try again'));
    expect(retry).toHaveBeenCalledOnce();
  });
});
