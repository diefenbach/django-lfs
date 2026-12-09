// Image slider of the optional lfs_carousel add-on. Autoplay pauses while the pointer or the keyboard focus is in the
// carousel and is off for visitors who prefer reduced motion. Below 768px every slide is as high as its own content.
// The screen reader labels come translated from the template's data attributes.
const carousel = document.querySelector('.carousel');
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

const swiper = new Swiper(carousel, {
    loop: true,
    autoHeight: true,
    breakpoints: {768: {autoHeight: false}},
    pagination: {el: '.swiper-pagination', clickable: true},
    navigation: {nextEl: '.swiper-button-next', prevEl: '.swiper-button-prev'},
    autoplay: reducedMotion ? false : {delay: 5000, pauseOnMouseEnter: true, disableOnInteraction: false},
    keyboard: true,
    a11y: {
        prevSlideMessage: carousel.dataset.prevSlideMessage,
        nextSlideMessage: carousel.dataset.nextSlideMessage,
        paginationBulletMessage: carousel.dataset.paginationBulletMessage,
        slideLabelMessage: carousel.dataset.slideLabelMessage,
    },
    on: {
        // Leaving the phone layout: the wrapper must stretch to the highest slide again.
        breakpoint(s) {
            if (!s.params.autoHeight) s.wrapperEl.style.height = '';
        },
    },
});

if (swiper.autoplay && !reducedMotion) {
    carousel.addEventListener('focusin', () => swiper.autoplay.pause());
    carousel.addEventListener('focusout', (event) => {
        if (!carousel.contains(event.relatedTarget)) swiper.autoplay.resume();
    });
}
