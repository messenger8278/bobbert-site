(() => {
 const root=document.documentElement,system=matchMedia('(prefers-color-scheme: dark)'),key='am2-appearance';
 let preference;
 try {const saved=localStorage.getItem(key);if(saved==='light'||saved==='dark')preference=saved;} catch {}
 function apply(){const dark=(preference|| (system.matches?'dark':'light'))==='dark';root.dataset.theme=dark?'dark':'light';const button=document.getElementById('theme-toggle');if(button){button.setAttribute('aria-pressed',String(dark));button.textContent=dark?'☀ Light mode':'☾ Dark mode';button.title=dark?'Switch to light mode':'Switch to dark mode';}}
 apply();
 system.addEventListener('change',()=>{if(!preference)apply();});
 addEventListener('storage',event=>{if(event.key===key||event.key===null){preference=['light','dark'].includes(event.newValue)?event.newValue:undefined;apply();}});
 addEventListener('DOMContentLoaded',()=>{apply();document.getElementById('theme-toggle').addEventListener('click',()=>{preference=root.dataset.theme==='dark'?'light':'dark';try{localStorage.setItem(key,preference);}catch{}apply();});});
})();
