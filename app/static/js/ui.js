(() => {
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  document.querySelectorAll(".password-toggle").forEach((button) => {
    button.addEventListener("click", () => {
      const input = document.getElementById(button.getAttribute("aria-controls"));
      if (!input) return;
      const showing = input.type === "text";
      input.type = showing ? "password" : "text";
      button.setAttribute("aria-label", showing ? "Show password" : "Hide password");
      button.querySelector("span").textContent = showing ? "👁" : "🙈";
    });
  });

  if (!reduceMotion) {
    const revealItems = document.querySelectorAll(
      ".card, .search-card, .stock-banner, .med-card, .detail-card, .action-card, .stat-box"
    );

    revealItems.forEach((item, index) => {
      item.classList.add("ui-reveal");
      item.style.setProperty("--reveal-delay", `${Math.min(index % 6, 5) * 55}ms`);
    });

    if ("IntersectionObserver" in window) {
      const observer = new IntersectionObserver(
        (entries) => {
          entries.forEach((entry) => {
            if (entry.isIntersecting) {
              entry.target.classList.add("is-visible");
              observer.unobserve(entry.target);
            }
          });
        },
        { threshold: 0.12 }
      );

      revealItems.forEach((item) => observer.observe(item));
    } else {
      revealItems.forEach((item) => item.classList.add("is-visible"));
    }
  }

  const searchInput = document.querySelector('input[type="search"]');
  if (searchInput) {
    searchInput.addEventListener("focus", () => {
      searchInput.closest(".search-card")?.classList.add("is-focused");
    });
    searchInput.addEventListener("blur", () => {
      searchInput.closest(".search-card")?.classList.remove("is-focused");
    });
  }

  document.querySelectorAll(".btn, .call-btn").forEach((button) => {
    button.addEventListener("pointerdown", () => button.classList.add("is-pressed"));
    ["pointerup", "pointerleave", "pointercancel"].forEach((eventName) => {
      button.addEventListener(eventName, () => button.classList.remove("is-pressed"));
    });
  });

  document.querySelectorAll(".lang-switch").forEach((switcher) => {
    switcher.querySelectorAll(".lang-btn").forEach((button) => {
      button.addEventListener("pointerenter", () => {
        switcher.classList.add("is-hovering");
        switcher.style.setProperty("--hover-language", button.textContent.trim());
      });
      button.addEventListener("pointerleave", () => {
        switcher.classList.remove("is-hovering");
      });
    });
  });

  document.querySelectorAll(".page-counter select").forEach((select) => {
    select.addEventListener("change", () => select.form?.submit());
  });

  const progressBar = document.querySelector(".scroll-progress span");
  const backToTop = document.querySelector(".back-to-top");

  const updateScrollUi = () => {
    const scrollable = document.documentElement.scrollHeight - window.innerHeight;
    const progress = scrollable > 0 ? (window.scrollY / scrollable) * 100 : 0;
    progressBar?.style.setProperty("width", `${Math.min(progress, 100)}%`);
    backToTop?.classList.toggle("is-visible", window.scrollY > 420);
  };

  updateScrollUi();
  window.addEventListener("scroll", updateScrollUi, { passive: true });
  backToTop?.addEventListener("click", () => {
    window.scrollTo({ top: 0, behavior: reduceMotion ? "auto" : "smooth" });
  });
})();
