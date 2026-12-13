(() => {
  const ko = document.documentElement.lang.startsWith('ko') || location.pathname.startsWith('/ko/');
  const dialog = document.createElement('dialog');
  dialog.className = 'nl-gallery';
  dialog.setAttribute('aria-label',ko?'기사 이미지':'Article images');
  dialog.innerHTML = '<div><button type="button">←</button><span></span><button type="button">→</button><a target="_blank" rel="noopener"></a><button type="button">×</button></div><img alt=""><p></p>';
  document.body.append(dialog);
  const [prev,next,close] = dialog.querySelectorAll('button');
  const full = dialog.querySelector('a');
  full.textContent = ko?'원본 크기':'Full size';
  [prev,next,close].forEach((b,i)=>b.setAttribute('aria-label',(ko?['이전','다음','닫기']:['Previous','Next','Close'])[i]));
  close.onclick=()=>dialog.close();
  dialog.onclick=e=>{if(e.target===dialog)dialog.close()};
  dialog.onkeydown=e=>{if(e.key==='ArrowLeft')prev.click();if(e.key==='ArrowRight')next.click()};
  for(const a of document.querySelectorAll('.nl-body article')){
    const imgs=[...a.querySelectorAll('figure img')];
    if(!imgs.length)continue;
    let index=0;
    function show(i){
      index=(i+imgs.length)%imgs.length;
      const src=imgs[index], pic=dialog.querySelector('img');
      pic.src=full.href=src.src; pic.alt=src.alt;
      dialog.querySelector('span').textContent=(index+1)+' / '+imgs.length;
      dialog.querySelector('p').textContent=src.closest('figure').querySelector('figcaption')?.textContent||src.alt;
      prev.disabled=next.disabled=imgs.length===1;
      prev.onclick=()=>show(index-1); next.onclick=()=>show(index+1);
      if(!dialog.open)dialog.showModal();
    }
    imgs.forEach((img,i)=>{
      let link=img.closest('a');
      if(!link){link=document.createElement('a');link.href=img.src;img.replaceWith(link);link.append(img)}
      link.addEventListener('click',e=>{if(e.metaKey||e.ctrlKey||!dialog.showModal)return;e.preventDefault();show(i)});
    });
    for(const pair of a.querySelectorAll('[data-compare]')){
      if(pair.querySelectorAll('img').length!==2)continue;
      const slider=document.createElement('input');slider.type='range';slider.value=50;
      slider.setAttribute('aria-label',ko?'이미지 비교':'Compare images');
      slider.oninput=()=>pair.style.setProperty('--split',slider.value+'%');
      pair.after(slider);
    }
  }
})();
document.querySelectorAll('.nl-stream video,.nl-stream img').forEach(media=>{
  const box=media.closest('figure');
  const ko=location.pathname.startsWith('/ko/');
  function unavailable(){
    if(box.querySelector('[role="status"]'))return;
    const note=document.createElement('p');
    note.setAttribute('role','status');
    note.textContent=ko?'자료를 불러올 수 없습니다. 아래 원본 프로젝트에서 확인해 주세요.':'Media unavailable. See the project page below.';
    box.insertBefore(note,box.querySelector('figcaption'));
  }
  media.addEventListener('error',unavailable);
  if(media.error || (media.tagName==='IMG' && media.complete && !media.naturalWidth))unavailable();
  if(media.tagName==='VIDEO'){
    media.addEventListener('playing',()=>{
      box.querySelector('[role="status"]')?.remove();
      document.querySelectorAll('.nl-stream video').forEach(other=>{if(other!==media)other.pause()});
    });
  }
});
