/*
 * Keyboard and focus handling for the card editors (src/components/card_editor.py).
 * Dash serves every .js file in assets/ automatically.
 *
 * - Escape closes the open editor without saving (clicks its Cancel button,
 *   so the server callback stays the single place that closes it).
 * - Opening an editor moves focus into it; closing returns focus to the
 *   pencil button that opened it.
 * - Tab stays inside the open editor.
 */
(function () {
  const FOCUSABLE =
    'input:not([disabled]):not([type="hidden"]), button:not([disabled]), [tabindex]:not([tabindex="-1"])';
  let opener = null;

  function openEditor() {
    return document.querySelector('.card-editor:not([hidden])');
  }

  function visibleFocusable(root) {
    return Array.from(root.querySelectorAll(FOCUSABLE)).filter(
      (el) => el.offsetParent !== null && !el.closest('[hidden]')
    );
  }

  document.addEventListener('click', function (event) {
    const button = event.target.closest('.edit-button');
    if (button) opener = button;
  });

  document.addEventListener('keydown', function (event) {
    const editor = openEditor();
    if (!editor) return;

    if (event.key === 'Escape') {
      // Let an open dropdown or date picker close first.
      if (event.defaultPrevented) return;
      const cancel = editor.querySelector('.card-editor__cancel');
      if (cancel) cancel.click();
      return;
    }

    if (event.key === 'Tab') {
      const items = visibleFocusable(editor.querySelector('.card-editor__dialog'));
      if (!items.length) return;
      const first = items[0];
      const last = items[items.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        last.focus();
        event.preventDefault();
      } else if (!event.shiftKey && document.activeElement === last) {
        first.focus();
        event.preventDefault();
      }
    }
  });

  // React to the server toggling the `hidden` attribute.
  new MutationObserver(function (mutations) {
    for (const m of mutations) {
      if (m.attributeName !== 'hidden' || !m.target.classList.contains('card-editor')) continue;
      if (!m.target.hidden) {
        const title = m.target.querySelector('.card-editor__input input');
        setTimeout(() => (title || m.target.querySelector('.card-editor__dialog')).focus(), 0);
      } else if (opener && document.contains(opener)) {
        opener.focus();
      } else if (opener) {
        // The card was re-rendered: focus its new pencil button.
        const slot = m.target.closest('.card-slot');
        const button = slot && slot.querySelector('.edit-button');
        if (button) button.focus();
      }
    }
  }).observe(document.documentElement, { attributes: true, subtree: true, attributeFilter: ['hidden'] });
})();
