(() => {
  'use strict';
  const series = JSON.parse(document.getElementById('chart-data').textContent);
  const names = JSON.parse(document.getElementById('site-names').textContent);
  const colors = ['#26795c', '#d58b34', '#4c77b2', '#ac5c8b', '#60863e', '#975944'];
  const groups = [...new Set(series.map(s => s.site_id + '/' + s.sensor_id))];
  const colorOf = s => colors[groups.indexOf(s.site_id + '/' + s.sensor_id) % colors.length];
  const formatter = new Intl.DateTimeFormat('pt-BR', {timeZone: 'America/Sao_Paulo', day:'2-digit', month:'2-digit', hour:'2-digit', minute:'2-digit'});
  const number = new Intl.NumberFormat('pt-BR', {maximumFractionDigits:2});
  const ns = 'http://www.w3.org/2000/svg';
  function el(tag, attrs={}, text) {
    const node = document.createElementNS(ns, tag);
    Object.entries(attrs).forEach(([k,v]) => node.setAttribute(k, v));
    if (text !== undefined) node.textContent = text;
    return node;
  }
  function draw(container) {
    const data = series.filter(s => s.field === container.dataset.field);
    if (!data.length) return;
    container.replaceChildren();
    document.querySelector(`[data-legend="${container.dataset.field}"]`).replaceChildren();
    const points = data.flatMap(s => s.points);
    let loX = Math.min(...points.map(p => Date.parse(p.t))), hiX = Math.max(...points.map(p => Date.parse(p.t)));
    const values = points.map(p => p.v);
    let loY = Math.min(...values), hiY = Math.max(...values);
    if (loX === hiX) { loX -= 600000; hiX += 600000; }
    const padding = (hiY-loY)*0.15 || Math.max(Math.abs(loY)*0.01, 1);
    loY -= padding; hiY += padding;
    const width=Math.max(container.clientWidth, 280), height=260, left=58, right=14, top=16, bottom=40;
    const x = t => left + (Date.parse(t)-loX)/(hiX-loX)*(width-left-right);
    const y = v => height-bottom-(v-loY)/(hiY-loY)*(height-top-bottom);
    const svg=el('svg', {viewBox:`0 0 ${width} ${height}`, role:'img', 'aria-label':container.dataset.title+' no período por local e sensor'});
    svg.append(el('title', {}, container.dataset.title+' em '+container.dataset.unit));
    for (let i=0;i<=4;i++) {
      const value=loY+(hiY-loY)*i/4, yy=y(value);
      svg.append(el('line',{x1:left,x2:width-right,y1:yy,y2:yy,class:'grid-line'}));
      svg.append(el('text',{x:left-10,y:yy+4,'text-anchor':'end'},number.format(value)));
    }
    const ticks=width<500?2:4;
    const axisFormat=width<500?new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Sao_Paulo',day:'2-digit',month:'2-digit'}):formatter;
    for (let i=0;i<=ticks;i++) {
      const instant=loX+(hiX-loX)*i/ticks;
      svg.append(el('text',{x:left+(width-left-right)*i/ticks,y:height-10,'text-anchor':i===0?'start':i===ticks?'end':'middle'},axisFormat.format(new Date(instant))));
    }
    const tooltip=document.createElement('div'); tooltip.className='chart-tooltip';tooltip.hidden=true;
    data.forEach(s => {
      const color=colorOf(s);let previous=null;
      const path=s.points.map(p => {const command=previous===null||previous!==p.segment?'M':'L';previous=p.segment;return `${command}${x(p.t)},${y(p.v)}`;}).join(' ');
      svg.append(el('path',{d:path,stroke:color,class:'series-line'}));
      s.points.forEach(p => {
        const label=`${names[s.site_id] || s.site_id} · ${s.sensor_id}\n${formatter.format(new Date(p.t))}\n${number.format(p.v)} ${s.unit}`;
        const dot=el('circle',{cx:x(p.t),cy:y(p.v),r:3.5,fill:color,class:'data-point',tabindex:0,'aria-label':label});
        dot.append(el('title',{},label));
        const show=()=>{tooltip.textContent=label;tooltip.hidden=false;const rect=container.getBoundingClientRect();tooltip.style.left=Math.max(0,Math.min(rect.width-230,x(p.t)/width*rect.width))+'px';tooltip.style.top='12px';};
        dot.addEventListener('pointerenter',show);dot.addEventListener('focus',show);
        dot.addEventListener('pointerleave',()=>tooltip.hidden=true);dot.addEventListener('blur',()=>tooltip.hidden=true);
        svg.append(dot);
      });
      const legend=document.querySelector(`[data-legend="${s.field}"]`), item=document.createElement('span'), dot=document.createElement('i');
      item.className='legend-item';dot.className='legend-dot';dot.style.background=color;
      item.append(dot,document.createTextNode(`${names[s.site_id] || s.site_id} · ${s.sensor_id}`));legend.append(item);
    });
    container.append(svg, tooltip);
  }
  document.querySelectorAll('.chart').forEach(container => {
    draw(container);
    let lastWidth=container.clientWidth;
    new ResizeObserver(() => {
      if(container.clientWidth!==lastWidth){lastWidth=container.clientWidth;draw(container);}
    }).observe(container);
  });
})();
