// Gastos Cartão — comportamentos de interface (iPhone / Safari first).
document.addEventListener("DOMContentLoaded", () => {
  // -------------------------------------------------------------------------
  // Avisos (mensagens flash): fechar manualmente e sumir sozinhos após alguns s.
  // -------------------------------------------------------------------------
  const dismissToast = (toast) => {
    if (!toast || toast.classList.contains("is-leaving")) return;
    toast.classList.add("is-leaving");
    const remove = () => toast.remove();
    toast.addEventListener("transitionend", remove, { once: true });
    window.setTimeout(remove, 320);
  };

  document.querySelectorAll(".gc-toast").forEach((toast) => {
    toast.querySelectorAll("[data-gc-dismiss]").forEach((button) => {
      button.addEventListener("click", () => dismissToast(toast));
    });

    const delay = Number(toast.dataset.autodismiss) || 0;
    if (delay > 0) {
      window.setTimeout(() => dismissToast(toast), delay);
    }
  });

  // -------------------------------------------------------------------------
  // Safari no iPhone: com o teclado aberto a tab bar flutuante subiria junto
  // com o campo. Recolhemos a barra enquanto houver um campo em edição.
  // -------------------------------------------------------------------------
  const isEditable = (element) =>
    element &&
    (element.tagName === "INPUT" ||
      element.tagName === "SELECT" ||
      element.tagName === "TEXTAREA") &&
    !["checkbox", "radio", "submit", "button"].includes(element.type);

  const syncTypingState = () => {
    document.body.classList.toggle("gc-typing", isEditable(document.activeElement));
  };

  document.addEventListener("focusin", syncTypingState);
  document.addEventListener("focusout", () => {
    window.setTimeout(syncTypingState, 60);
  });

  // -------------------------------------------------------------------------
  // Menu da conta: fecha ao navegar pelo teclado/escape (Bootstrap cuida do resto).
  // -------------------------------------------------------------------------
  document.querySelectorAll(".gc-menu .dropdown-item").forEach((item) => {
    item.addEventListener("click", () => {
      const toggle = document.querySelector('[data-bs-toggle="dropdown"][aria-expanded="true"]');
      if (toggle && window.bootstrap && window.bootstrap.Dropdown) {
        window.bootstrap.Dropdown.getOrCreateInstance(toggle).hide();
      }
    });
  });

  // -------------------------------------------------------------------------
  // PWA: service worker em escopo raiz (página offline + cache de estáticos).
  // Só registra em contexto seguro (HTTPS ou localhost).
  // -------------------------------------------------------------------------
  if ("serviceWorker" in navigator && window.isSecureContext) {
    const swUrl = document.body.dataset.swUrl || "/sw.js";
    window.addEventListener("load", () => {
      navigator.serviceWorker.register(swUrl, { scope: "/" }).catch(() => {});
    });
  }

  // -------------------------------------------------------------------------
  // PWA: aviso de instalação.
  // - Android/desktop (Chrome, Edge, Samsung): botão "Instalar" via
  //   beforeinstallprompt.
  // - iPhone (Safari): instrução para Compartilhar > Adicionar à Tela de Início.
  // O aviso só aparece para usuários autenticados (nunca sobre login/cadastro),
  // some ao instalar, ao abrir em modo standalone ou ao ser fechado, e fica
  // oculto enquanto o navegador não oferecer a instalação.
  // -------------------------------------------------------------------------
  const banner = document.getElementById("gc-install-banner");
  const isAuthedPage = document.body.classList.contains("gc-authed");

  if (banner && isAuthedPage) {
    const DISMISS_KEY = "gc-install-dismissed";
    const bannerText = document.getElementById("gc-install-text");
    const installButton = document.getElementById("gc-install-action");
    const dismissButton = document.getElementById("gc-install-dismiss");

    const isStandalone = () =>
      (window.matchMedia && window.matchMedia("(display-mode: standalone)").matches) ||
      window.navigator.standalone === true;

    const isIosSafari = () => {
      const ua = navigator.userAgent || "";
      const isIos =
        /iphone|ipad|ipod/i.test(ua) ||
        (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
      const isOtherBrowser = /CriOS|FxiOS|EdgiOS|OPiOS|Chrome|Android/i.test(ua);
      return isIos && !isOtherBrowser;
    };

    const wasDismissed = () => {
      try {
        return window.localStorage.getItem(DISMISS_KEY) === "1";
      } catch (error) {
        return false;
      }
    };

    const rememberDismiss = () => {
      try {
        window.localStorage.setItem(DISMISS_KEY, "1");
      } catch (error) {
        /* navegação privada pode bloquear o localStorage */
      }
    };

    const hideBanner = () => {
      banner.hidden = true;
    };

    const setBannerState = (state) => {
      if (isStandalone() || wasDismissed()) {
        hideBanner();
        return;
      }
      const states = {
        ready: { text: "Pronto para instalar — toque em Instalar", action: true },
        ios: { text: "Toque em Compartilhar e escolha “Adicionar à Tela de Início”.", action: false },
        installed: { text: "", action: false }, // hideBanner será chamado
      };
      const cfg = states[state];
      if (!cfg) {
        hideBanner();
        return;
      }
      if (bannerText) bannerText.textContent = cfg.text;
      if (installButton) installButton.hidden = !cfg.action;
      banner.hidden = false;
      if (state === 'installed') hideBanner();
    };

    let deferredPrompt = null;

    window.addEventListener("beforeinstallprompt", (event) => {
      event.preventDefault();
      deferredPrompt = event;
      setBannerState('ready');
    });

    window.addEventListener("appinstalled", () => {
      deferredPrompt = null;
      rememberDismiss();
      setBannerState('installed');
    });

    if (installButton) {
      installButton.addEventListener("click", async () => {
        if (!deferredPrompt) return;
        deferredPrompt.prompt();
        try {
          await deferredPrompt.userChoice;
        } catch (error) {
          /* prompt cancelado ou indisponível */
        }
        deferredPrompt = null;
        hideBanner();
      });
    }

    if (dismissButton) {
      dismissButton.addEventListener("click", () => {
        rememberDismiss();
        hideBanner();
      });
    }

    if (isIosSafari()) {
      setBannerState('ios');
    } else {
      // Android/desktop: só exibe quando o navegador disparar beforeinstallprompt.
      hideBanner();
    }

    if (window.matchMedia) {
      const standaloneQuery = window.matchMedia("(display-mode: standalone)");
      const onStandaloneChange = (event) => {
        if (event.matches) hideBanner();
      };
      if (standaloneQuery.addEventListener) {
        standaloneQuery.addEventListener("change", onStandaloneChange);
      }
    }
  }

  // -------------------------------------------------------------------------
  // iPhone (Safari): <input type="month"> não é suportado nativamente.
  // Trocamos por dois <select> (Mês e Ano) sincronizados com o campo original
  // (que continua enviando o valor no formato YYYY-MM esperado pelo Django).
  // -------------------------------------------------------------------------
  const supportsMonthInput = (() => {
    try {
      const probe = document.createElement("input");
      probe.type = "month";
      return probe.type === "month";
    } catch (error) {
      return false;
    }
  })();

  if (!supportsMonthInput) {
    const MONTH_NAMES = [
      "Janeiro",
      "Fevereiro",
      "Março",
      "Abril",
      "Maio",
      "Junho",
      "Julho",
      "Agosto",
      "Setembro",
      "Outubro",
      "Novembro",
      "Dezembro",
    ];

    const enhanceMonthInput = (input) => {
      if (!input || input.dataset.gcMonthEnhanced === "1") return;
      input.dataset.gcMonthEnhanced = "1";

      const match = /^(\d{4})-(\d{2})$/.exec(input.value || "");
      const initialYear = match ? Number(match[1]) : null;
      const initialMonth = match ? match[2] : "";
      const currentYear = new Date().getFullYear();

      const years = [];
      for (let year = currentYear + 20; year >= currentYear - 10; year -= 1) {
        years.push(year);
      }
      if (initialYear && !years.includes(initialYear)) {
        years.push(initialYear);
        years.sort((a, b) => b - a);
      }

      const wrapper = document.createElement("div");
      wrapper.className = "gc-month-fallback";

      const monthSelect = document.createElement("select");
      monthSelect.className = "form-select gc-month-select";
      monthSelect.setAttribute("aria-label", "Mês");

      const monthPlaceholder = document.createElement("option");
      monthPlaceholder.value = "";
      monthPlaceholder.textContent = "Mês";
      monthSelect.appendChild(monthPlaceholder);

      MONTH_NAMES.forEach((name, index) => {
        const option = document.createElement("option");
        option.value = String(index + 1).padStart(2, "0");
        option.textContent = name;
        monthSelect.appendChild(option);
      });

      const yearSelect = document.createElement("select");
      yearSelect.className = "form-select gc-month-year";
      yearSelect.setAttribute("aria-label", "Ano");
      years.forEach((year) => {
        const option = document.createElement("option");
        option.value = String(year);
        option.textContent = String(year);
        yearSelect.appendChild(option);
      });

      monthSelect.value = initialMonth;
      yearSelect.value = String(initialYear || currentYear);

      // O label do formulário aponta para o id do campo; movemos o id para o
      // select de mês para que tocar no label foque o controle visível.
      if (input.id) {
        monthSelect.id = input.id;
        input.removeAttribute("id");
      }

      if (input.required) {
        monthSelect.required = true;
        input.required = false;
      }

      const syncValue = () => {
        input.value = monthSelect.value ? `${yearSelect.value}-${monthSelect.value}` : "";
      };

      monthSelect.addEventListener("change", syncValue);
      yearSelect.addEventListener("change", syncValue);

      input.type = "hidden";
      input.hidden = true;

      const parent = input.parentNode;
      parent.insertBefore(wrapper, input);
      wrapper.appendChild(monthSelect);
      wrapper.appendChild(yearSelect);
      wrapper.appendChild(input);
    };

    document.querySelectorAll('input[type="month"]').forEach(enhanceMonthInput);
  }
});
