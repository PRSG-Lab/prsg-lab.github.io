(() => {
  const toc = document.querySelector('.nl-toc');
  if (!toc) return;
  const ko = document.documentElement.lang.startsWith('ko');
  const root = toc.querySelector('details');
  const chapters = [];
  const links = new Map();
  const all = document.createElement('button');
  all.type = 'button';
  all.className = 'nl-toc-all';
  function label() {
    const expanded = chapters.every(item => item.open);
    all.textContent = ko ? (expanded ? '전체 접기' : '전체 펼치기') : (expanded ? 'Collapse all' : 'Expand all');
  }
  for (const [index, anchor] of [...toc.querySelectorAll('ol > li > a')].entries()) {
    const section = document.getElementById(anchor.hash.slice(1));
    if (!section || !section.closest('.nl-body')) continue;
    const headings = section.querySelectorAll('article[id] > h3:first-child, :scope > h3');
    if (!headings.length) continue;
    const item = anchor.parentElement;
    const group = document.createElement('details');
    const summary = document.createElement('summary');
    const title = document.createElement('span');
    title.textContent = anchor.textContent;
    const count = document.createElement('span');
    count.className = 'nl-toc-count';
    count.textContent = headings.length;
    summary.append(title, count);
    const list = document.createElement('ul');
    headings.forEach((heading, number) => {
      const target = heading.closest('article[id]') || heading;
      if (!target.id) target.id = section.id + '-topic-' + (number + 1);
      const li = document.createElement('li');
      const link = document.createElement('a');
      link.href = '#' + target.id;
      link.textContent = heading.textContent.trim();
      li.append(link);
      list.append(li);
      links.set(link.hash, {link, group});
    });
    const jump = document.createElement('li');
    anchor.className = 'nl-toc-jump';
    anchor.textContent = ko ? '장 시작으로 이동 ↑' : 'Go to section start ↑';
    anchor.setAttribute('aria-label', title.textContent + ' · ' + anchor.textContent);
    jump.append(anchor);
    list.append(jump);
    links.set(anchor.hash, {link:anchor, group});
    group.append(summary, list);
    group.open = index === 0 && !location.hash && matchMedia('(min-width:721px)').matches;
    group.addEventListener('toggle', label);
    item.append(group);
    chapters.push(group);
  }
  if (!chapters.length) return;
  all.onclick = () => {
    const open = chapters.some(item => !item.open);
    chapters.forEach(item => {item.open = open});
    label();
  };
  root.insertBefore(all, root.querySelector('ol'));
  label();
  function reveal() {
    toc.querySelector('[aria-current]')?.removeAttribute('aria-current');
    const active = links.get(location.hash);
    if (!active) return;
    active.group.open = true;
    active.link.setAttribute('aria-current', 'location');
  }
  reveal();
  window.addEventListener('hashchange', reveal);
})();
