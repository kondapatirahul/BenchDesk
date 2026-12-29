function openSection() {
  const section = document.getElementById(location.hash.slice(1));
  if (section instanceof HTMLDetailsElement) {
    section.open = true;
    section.scrollIntoView();
    section.querySelector('input:not([type=hidden])')?.focus({preventScroll: true});
  }
}
window.addEventListener("hashchange", openSection);
openSection();
