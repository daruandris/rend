document.addEventListener("click", (event) => {
  const button = event.target.closest(".material-videos__play, .material-videos__next");
  if (!button) return;

  const gallery = button.closest(".material-videos");
  const videos = Array.from(gallery.querySelectorAll("video"));
  const currentIndex = videos.findIndex((video) => !video.hidden);
  const currentVideo = videos[currentIndex];

  if (button.matches(".material-videos__play")) {
    currentVideo.play().catch(() => currentVideo.focus());
    return;
  }

  const nextVideo = videos[(currentIndex + 1) % videos.length];
  currentVideo.pause();
  currentVideo.hidden = true;
  nextVideo.preload = "metadata";
  nextVideo.hidden = false;
  gallery.querySelector(".material-videos__play").hidden = false;
  gallery.querySelector("figcaption").textContent = nextVideo.getAttribute("aria-label");
});

document.addEventListener("playing", (event) => {
  if (!event.target.matches(".material-videos__frame video:not([hidden])")) return;

  const playButton = event.target.parentElement.querySelector(".material-videos__play");
  if (playButton === document.activeElement) event.target.focus();
  playButton.hidden = true;
}, true);
