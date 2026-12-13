/** Where the theme choice is stored, and the event fired when it changes. */
export const THEME_KEY = "studenthub-theme";
export const THEME_EVENT = "studenthub-theme-change";

/**
 * Runs in <head> before the first paint (see app/layout.tsx): applies the saved theme, or the system
 * setting when the student has not chosen one, and keeps following the system setting in that case.
 */
export const THEME_SCRIPT = `(function(){var d=document.documentElement;function saved(){try{var t=localStorage.getItem("${THEME_KEY}");return t==="light"||t==="dark"?t:null}catch(e){return null}}var m=window.matchMedia?window.matchMedia("(prefers-color-scheme: dark)"):null;function apply(){d.setAttribute("data-theme",saved()||(m&&m.matches?"dark":"light"));window.dispatchEvent(new Event("${THEME_EVENT}"))}apply();if(m&&m.addEventListener)m.addEventListener("change",apply)})()`;
