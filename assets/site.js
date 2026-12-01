(function(){
var R=document.documentElement,B=document.body,root=B.dataset.root||'./';
try{var t=localStorage.getItem('ncn-theme');if(t)R.setAttribute('data-theme',t)}catch(e){}
var th=document.getElementById('th');
if(th)th.onclick=function(){var d=R.getAttribute('data-theme')?R.getAttribute('data-theme')==='dark':matchMedia('(prefers-color-scheme: dark)').matches;var n=d?'light':'dark';R.setAttribute('data-theme',n);try{localStorage.setItem('ncn-theme',n)}catch(e){}};
var sf=document.getElementById('sf');
if(sf)sf.onsubmit=function(e){e.preventDefault();var q=document.getElementById('q').value.trim();
 if(B.dataset.page==='home'&&window.NCN&&NCN.search){NCN.search(q);location.hash='#plants'}else{location.href=root+(q?'?q='+encodeURIComponent(q):'')+'#plants'}};
var T={en:{ph:'Search the site: plant, recipe, article',n0:'Home',n1:'Plants',n2:'Kitchen',n3:'Traditional medicine',n4:'Foraging & preserving',n5:'Safety',n6:'Articles'},
fr:{ph:'Rechercher : plante, recette, article',n0:'Accueil',n1:'Plantes',n2:'Cuisine',n3:'Médecine traditionnelle',n4:'Cueillette et conservation',n5:'Sécurité',n6:'Articles'}};
var els=[].slice.call(document.querySelectorAll('[data-i]'));T.ru={};
els.forEach(function(e){T.ru[e.dataset.i]=e.tagName==='INPUT'?e.placeholder:e.textContent});
function lang(l){if(!T[l])return;els.forEach(function(e){var v=T[l][e.dataset.i];if(v===undefined)return;if(e.tagName==='INPUT')e.placeholder=v;else e.textContent=v});
 if(B.dataset.page==='home')R.lang=l;try{localStorage.setItem('ncn-lang',l)}catch(e){}if(window.NCN&&NCN.lang)NCN.lang(l)}
var ls=document.getElementById('lang');
if(ls){ls.onchange=function(e){lang(e.target.value)};try{var l=localStorage.getItem('ncn-lang');if(l&&T[l]){ls.value=l;lang(l)}}catch(e){}}
window.NCN=window.NCN||{};
})();
