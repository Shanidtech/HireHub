/* HireHub: small progressive-enhancement helpers. No framework required. */
(function () {
  "use strict";

  // Mobile sidebar toggle for candidate / recruiter dashboards.
  var sidebar = document.getElementById("dashSidebar");
  var backdrop = document.querySelector(".dash-backdrop");
  function setSidebar(open) {
    if (!sidebar) return;
    sidebar.classList.toggle("open", open);
    if (backdrop) backdrop.classList.toggle("show", open);
    var toggle = document.querySelector("[data-sidebar-toggle]");
    if (toggle) toggle.setAttribute("aria-expanded", open ? "true" : "false");
  }
  document.querySelectorAll("[data-sidebar-toggle]").forEach(function (btn) {
    btn.addEventListener("click", function () { setSidebar(!sidebar.classList.contains("open")); });
  });
  document.querySelectorAll("[data-sidebar-close]").forEach(function (el) {
    el.addEventListener("click", function () { setSidebar(false); });
  });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") setSidebar(false); });

  // Prevent double submits and give loading feedback on POST forms.
  document.querySelectorAll("form[method='post']").forEach(function (form) {
    form.addEventListener("submit", function (e) {
      if (e.defaultPrevented) return;
      var btn = form.querySelector("button[type='submit']:not([disabled])");
      if (!btn || form.dataset.submitted) return;
      form.dataset.submitted = "1";
      // Defer so the clicked button's name/value is still sent with the form.
      window.setTimeout(function () {
        form.querySelectorAll("button[type='submit']").forEach(function (b) {
          b.disabled = true;
          if (b === btn || b.contains(btn)) {
            b.insertAdjacentHTML("afterbegin", '<span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>');
          }
        });
      }, 0);
    });
  });

  // Restore buttons if the page is shown again from the back/forward cache.
  window.addEventListener("pageshow", function (e) {
    if (!e.persisted) return;
    document.querySelectorAll("form[data-submitted]").forEach(function (form) {
      delete form.dataset.submitted;
      form.querySelectorAll("button[type='submit']").forEach(function (b) {
        b.disabled = false;
        var spinner = b.querySelector(".spinner-border");
        if (spinner) spinner.remove();
      });
    });
  });

  // Auto-dismiss success/info messages after a few seconds (errors stay).
  document.querySelectorAll(".alert-success, .alert-info").forEach(function (alert) {
    window.setTimeout(function () {
      if (window.bootstrap && document.body.contains(alert)) {
        bootstrap.Alert.getOrCreateInstance(alert).close();
      }
    }, 6000);
  });

  // Profile picture real-time preview helper
  var picInput = document.querySelector('input[type="file"][name$="profile_picture"]');
  var imgPreview = document.getElementById("avatarPreviewImage");
  var fallbackBadge = document.getElementById("avatarFallbackBadge");
  var clearBtn = document.getElementById("clearPictureBtn");

  if (picInput && (imgPreview || fallbackBadge)) {
    var previousUrl = null;

    function resetPreview() {
      if (previousUrl) {
        URL.revokeObjectURL(previousUrl);
        previousUrl = null;
      }
      if (imgPreview) {
        imgPreview.src = "";
        imgPreview.classList.add("d-none");
      }
      if (fallbackBadge) {
        fallbackBadge.classList.remove("d-none");
      }
      if (clearBtn) {
        clearBtn.classList.add("d-none");
      }
    }

    picInput.addEventListener("change", function () {
      if (this.files && this.files[0]) {
        var file = this.files[0];
        if (previousUrl) {
          URL.revokeObjectURL(previousUrl);
        }
        previousUrl = URL.createObjectURL(file);
        if (imgPreview) {
          imgPreview.src = previousUrl;
          imgPreview.classList.remove("d-none");
        }
        if (fallbackBadge) {
          fallbackBadge.classList.add("d-none");
        }
        if (clearBtn) {
          clearBtn.classList.remove("d-none");
        }
      } else {
        resetPreview();
      }
    });

    if (clearBtn) {
      clearBtn.addEventListener("click", function () {
        picInput.value = "";
        resetPreview();
      });
    }
  }
})();

