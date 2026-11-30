/* Atualiza os resultados sem interromper uma revisão de texto aberta. */
(() => {
  const script = document.currentScript;
  const seconds = Number(script?.dataset.refreshSeconds || 30);
  function refresh() {
    if (document.querySelector('.ocr-editor[open]')) {
      window.setTimeout(refresh, seconds * 1000);
      return;
    }
    window.location.reload();
  }
  window.setTimeout(refresh, seconds * 1000);
})();
