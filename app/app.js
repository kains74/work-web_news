'use strict';
const dateInput=document.getElementById('news-date');
if(dateInput) dateInput.addEventListener('change',()=>{if(dateInput.value){if(dateInput.form.requestSubmit)dateInput.form.requestSubmit();else dateInput.form.submit();}});
const cards=[...document.querySelectorAll('.news')];
if(!cards.length){for(const id of ['prev','play','next','now-title','speed']){const el=document.getElementById(id);if(el)el.disabled=true;}}
if(cards.length){
const $=id=>document.getElementById(id);
const synth=window.speechSynthesis;
const audio=new Audio();
let index=0, modalIndex=0, playing=false, paused=false, generation=0, utterance=null;
const data=i=>cards[i].dataset;
function setPlaying(v){playing=v;$('play').textContent=v?'Ⅱ':'▶';$('play').setAttribute('aria-label',v?'Пауза':'Воспроизвести');}
function stop(){generation++;if(synth)synth.cancel();audio.pause();audio.removeAttribute('src');audio.load();paused=false;utterance=null;setPlaying(false);}
function select(i){stop();index=(i+cards.length)%cards.length;cards.forEach((c,j)=>c.classList.toggle('current',j===index));$('now-title').textContent=data(index).title;$('progress').value=0;$('status').textContent='Готово';}
function finish(g){if(g!==generation)return;setPlaying(false);paused=false;$('progress').value=100;if(index<cards.length-1){select(index+1);start();}else $('status').textContent='Завершено';}
function start(){const d=data(index),g=++generation;$('progress').value=0;setPlaying(true);$('status').textContent='Слушаем';
if(d.audio){audio.src=d.audio;audio.playbackRate=Number($('speed').value);audio.onended=()=>finish(g);audio.ontimeupdate=()=>{if(g===generation&&audio.duration)$('progress').value=100*audio.currentTime/audio.duration;};audio.play().catch(()=>{if(g===generation){setPlaying(false);$('status').textContent='Ошибка аудио';}});return;}
if(!synth||!window.SpeechSynthesisUtterance){setPlaying(false);$('status').textContent='Озвучка недоступна';return;}
utterance=new SpeechSynthesisUtterance(d.title+'. '+d.text);utterance.lang='ru-RU';utterance.rate=Number($('speed').value);utterance.onboundary=e=>{if(g===generation&&utterance)$('progress').value=100*e.charIndex/utterance.text.length;};utterance.onend=()=>finish(g);utterance.onerror=()=>{if(g===generation){setPlaying(false);paused=false;$('status').textContent='Озвучка недоступна';}};synth.speak(utterance);}
function toggle(){if(playing){if(data(index).audio)audio.pause();else synth.pause();paused=true;setPlaying(false);$('status').textContent='Пауза';}else if(paused){if(data(index).audio){audio.play().catch(()=>{setPlaying(false);$('status').textContent='Ошибка аудио';});}else synth.resume();paused=false;setPlaying(true);$('status').textContent='Слушаем';}else start();}
function move(i){const run=playing;select(i);if(run)start();}
function open(i){modalIndex=i;const d=data(i);$('modal-source').textContent=d.source;$('modal-title').textContent=d.title;$('modal-text').textContent=d.text;$('article').showModal();}
$('play').onclick=toggle;$('prev').onclick=()=>move(index-1);$('next').onclick=()=>move(index+1);$('now-title').onclick=()=>open(index);$('speed').onchange=()=>{if(data(index).audio){audio.playbackRate=Number($('speed').value);}else if(playing||paused){select(index);start();}};
$('close').onclick=()=>$('article').close();$('modal-play').onclick=()=>{select(modalIndex);start();$('article').close();};
cards.forEach((c,i)=>{c.querySelector('.headline').onclick=()=>open(i);c.querySelector('.excerpt').onclick=()=>open(i);c.querySelector('.listen').onclick=()=>{if(index===i&&playing)toggle();else{select(i);start();}};const buttons=[...c.querySelectorAll('.reaction')];buttons.forEach(b=>b.onclick=()=>{const was=b.getAttribute('aria-pressed')==='true';buttons.forEach(x=>x.setAttribute('aria-pressed','false'));b.setAttribute('aria-pressed',String(!was));});});
window.addEventListener('pagehide',stop);select(0);
}
