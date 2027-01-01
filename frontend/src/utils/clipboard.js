/**
 * Copy text to the clipboard.
 * Falls back to a hidden textarea + execCommand when the async Clipboard API
 * is unavailable (e.g. self-hosted instances served over plain HTTP on a LAN).
 */
export async function copyText(text) {
  if (navigator.clipboard && window.isSecureContext) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (err) {
      console.error('Clipboard API failed, trying fallback:', err);
    }
  }

  const textarea = document.createElement('textarea');
  textarea.value = text;
  textarea.setAttribute('readonly', '');
  textarea.style.position = 'fixed';
  textarea.style.top = '-9999px';
  textarea.style.opacity = '0';
  document.body.appendChild(textarea);
  textarea.select();

  let copied = false;
  try {
    copied = document.execCommand('copy');
  } catch (err) {
    console.error('Clipboard fallback failed:', err);
  } finally {
    document.body.removeChild(textarea);
  }

  return copied;
}
