const stories = document.querySelectorAll('.reveal');

const observer = new IntersectionObserver(
  (entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.style.animationPlayState = 'running';
        observer.unobserve(entry.target);
      }
    });
  },
  { threshold: 0.15 },
);

stories.forEach((story, index) => {
  story.style.animationDelay = `${index * 70}ms`;
  story.style.animationPlayState = 'paused';
  observer.observe(story);
});
