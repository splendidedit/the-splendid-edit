(function () {
  var toggle = document.querySelector("[data-nav-toggle]");
  var menu = document.querySelector("[data-nav-menu]");
  var closeBtn = document.querySelector("[data-nav-close]");

  function setOpen(open) {
    if (!menu || !toggle) return;
    menu.classList.toggle("is-open", open);
    toggle.setAttribute("aria-expanded", open ? "true" : "false");
    menu.setAttribute("aria-hidden", open ? "false" : "true");
    document.body.classList.toggle("nav-open", open);
  }

  if (toggle && menu) {
    toggle.addEventListener("click", function () {
      setOpen(!menu.classList.contains("is-open"));
    });
  }
  if (closeBtn) {
    closeBtn.addEventListener("click", function () { setOpen(false); });
  }
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") setOpen(false);
  });

  document.querySelectorAll("img").forEach(function (img) {
    if (!img.getAttribute("decoding")) img.decoding = "async";
    var hero = img.closest(".story-hero-media, .home-lead");
    if (!hero && !img.getAttribute("loading")) img.loading = "lazy";
    img.addEventListener("error", function () {
      var frame = img.closest("figure, .article-img-block, .inline-image, .article-image, .story-hero-media");
      img.remove();
      if (frame) frame.classList.add("is-missing");
    });
  });

  document.querySelectorAll("form[data-newsletter]").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      var input = form.querySelector('input[type="email"]');
      var button = form.querySelector("button");
      var msg = form.querySelector("[data-newsletter-msg]");
      var email = (input && input.value || "").trim();
      if (!email || !button) return;
      button.disabled = true;
      var previous = button.textContent;
      button.textContent = "Sending";
      if (msg) msg.textContent = "";
      fetch("https://formsubmit.co/ajax/hello@worldofsplendid.com", {
        method: "POST",
        headers: { "Content-Type": "application/json", "Accept": "application/json" },
        body: JSON.stringify({
          email: email,
          _subject: "New subscriber: " + email,
          _template: "table"
        })
      }).then(function (res) { return res.json(); }).then(function (data) {
        if (!data || !data.success) throw new Error("fail");
        if (msg) msg.textContent = "You’re subscribed. Welcome to The Edit.";
        form.reset();
      }).catch(function () {
        if (msg) msg.textContent = "Something went wrong. Please try again.";
      }).then(function () {
        button.disabled = false;
        button.textContent = previous;
      });
    });
  });
})();
