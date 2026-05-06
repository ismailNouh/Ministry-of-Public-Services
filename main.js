// Scroll animation for sections
const sections = document.querySelectorAll(".section");

const observer = new IntersectionObserver(entries=>{
  entries.forEach(entry=>{
    if(entry.isIntersecting){
      entry.target.style.opacity = "1";
      entry.target.style.transform = "translateY(0)";
      entry.target.style.transition = "1s ease";
    }
  });
},{threshold:0.2});

sections.forEach(sec=>observer.observe(sec));

// Gallery animation
const galleryImages = document.querySelectorAll(".gallery img");

const imgObserver = new IntersectionObserver(entries=>{
  entries.forEach(entry=>{
    if(entry.isIntersecting){
      entry.target.classList.add("show");
    }
  });
},{threshold:0.3});

galleryImages.forEach(img=>imgObserver.observe(img));

// Smooth scroll
document.querySelectorAll("a[href^='#']").forEach(link=>{
  link.addEventListener("click",e=>{
    e.preventDefault();
    document.querySelector(link.getAttribute("href"))
      .scrollIntoView({behavior:"smooth"});
  });
});
// Mobile menu toggle
const menuToggle = document.getElementById("menuToggle");
const navLinks = document.getElementById("navLinks");

menuToggle.addEventListener("click", ()=>{
  navLinks.classList.toggle("open");
});

// Close menu on link click (mobile)
document.querySelectorAll(".nav-links a").forEach(link=>{
  link.addEventListener("click",()=>{
    navLinks.classList.remove("open");
  });
});

