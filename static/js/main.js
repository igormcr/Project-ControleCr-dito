// Gastos Cartão — comportamentos mínimos de interface.
document.addEventListener("DOMContentLoaded", () => {
  // Mensagens de sucesso somem sozinhas depois de alguns segundos.
  document.querySelectorAll("[data-autodismiss]").forEach((element) => {
    const delay = Number(element.dataset.autodismiss) || 7000;
    window.setTimeout(() => {
      if (window.bootstrap && window.bootstrap.Alert) {
        window.bootstrap.Alert.getOrCreateInstance(element).close();
      } else {
        element.remove();
      }
    }, delay);
  });
});
