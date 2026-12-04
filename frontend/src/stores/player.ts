import { writable, get } from 'svelte/store';
import type { News } from '../types';
export interface PlayerState {
  items: News[]; index: number; playing: boolean; paused: boolean;
  progress: number; speed: number; status: string;
}
const DEFAULT_SPEED = 1;
export function createPlayer() {
  const store = writable<PlayerState>({items: [], index: 0, playing: false, paused: false, progress: 0, speed: DEFAULT_SPEED, status: 'Пусто'});
  const patch = (value: Partial<PlayerState>) => store.update(s => ({...s, ...value}));
  let generation = 0, audio: HTMLAudioElement | null = null, utterance: SpeechSynthesisUtterance | null = null;
  function stopMedia() {
    generation++;
    if (utterance && 'speechSynthesis' in window) window.speechSynthesis.cancel();
    utterance = null;
    if (audio) { audio.onended = null; audio.ontimeupdate = null; audio.onerror = null; audio.pause(); audio.removeAttribute('src'); audio.load(); audio = null; }
    patch({playing:false, paused:false});
  }
  function setQueue(items: News[]) {
    stopMedia(); patch({items, index:0, progress:0, status:items.length?'Готово':'Пусто'});
  }
  function reset() {
    setQueue([]);
    patch({speed: DEFAULT_SPEED});
  }
  function syncQueue(items: News[]) {
    const previous=get(store), id=previous.items[previous.index]?.id;
    const i=items.findIndex(n=>n.id===id);
    if(i>=0){patch({items,index:i});return;}
    stopMedia();
    patch({items,index:Math.min(previous.index,Math.max(0,items.length-1)),progress:0,status:items.length?'Готово':'Пусто'});
  }
  function select(index: number) {
    const s=get(store); if (!s.items.length) return;
    stopMedia(); patch({index:(index+s.items.length)%s.items.length, progress:0, status:'Готово'});
  }
  function fail(g: number, status: string) { if (g===generation) {stopMedia();patch({status});} }
  function finish(g: number) {
    if(g!==generation)return;
    const s=get(store); stopMedia(); patch({progress:100,status:'Завершено'});
    if(s.index<s.items.length-1){select(s.index+1);start();}
  }
  function start() {
    const s=get(store), item=s.items[s.index]; if(!item)return;
    stopMedia(); const g=generation;
    patch({playing:true,paused:false,progress:0,status:'Слушаем'});
    if(item.audio_url) {
      const el=new Audio(item.audio_url);audio=el;el.playbackRate=s.speed;
      el.onended=()=>finish(g);el.onerror=()=>fail(g,'Ошибка аудио');
      el.ontimeupdate=()=>{if(g===generation&&Number.isFinite(el.duration)&&el.duration>0)patch({progress:Math.min(100,100*el.currentTime/el.duration)});};
      el.play().catch(()=>fail(g,'Не удалось запустить аудио'));return;
    }
    if(!('speechSynthesis' in window)||!('SpeechSynthesisUtterance' in window)){fail(g,'Озвучка недоступна');return;}
    const speech=new SpeechSynthesisUtterance(item.title+'. '+item.text);utterance=speech;
    speech.lang='ru-RU';speech.rate=s.speed;
    speech.onboundary=e=>{if(g===generation)patch({progress:Math.min(100,100*e.charIndex/speech.text.length)});};
    speech.onend=()=>finish(g);speech.onerror=()=>fail(g,'Озвучка недоступна');
    window.speechSynthesis.speak(speech);
  }
  function toggle() {
    const s=get(store);if(!s.items.length)return;
    if(s.playing){if(audio)audio.pause();else if(utterance)window.speechSynthesis.pause();patch({playing:false,paused:true,status:'Пауза'});}
    else if(s.paused){const g=generation;patch({playing:true,paused:false,status:'Слушаем'});if(audio)audio.play().catch(()=>fail(g,'Не удалось продолжить аудио'));else if(utterance)window.speechSynthesis.resume();else start();}
    else start();
  }
  function move(delta: number){const s=get(store);if(!s.items.length)return;select(s.index+delta);if(s.playing)start();}
  function listen(id:number){const s=get(store),i=s.items.findIndex(n=>n.id===id);if(i<0)return;if(i===s.index&&(s.playing||s.paused))toggle();else{select(i);start();}}
  function speed(value:number){if(![1,1.25,1.5,2].includes(value))return;patch({speed:value});if(audio)audio.playbackRate=value;else if(utterance){const s=get(store);if(s.playing)start();else if(s.paused){select(s.index);}}}
  function stop(){stopMedia();patch({progress:0,status:get(store).items.length?'Готово':'Пусто'});}
  return {subscribe:store.subscribe,setQueue,reset,syncQueue,toggle,move,listen,speed,stop};
}
