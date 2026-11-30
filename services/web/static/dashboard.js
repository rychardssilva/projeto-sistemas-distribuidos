(() => {
  'use strict';
  const series = JSON.parse(document.getElementById('chart-data').textContent);
  const names = JSON.parse(document.getElementById('site-names').textContent);
  const palette = ['#087fce', '#dc354f', '#cc7900', '#138860', '#7844bd', '#965a43'];
  const keys = [...new Set(series.map(s => s.site_id + '/' + s.sensor_id))];
  const number = new Intl.NumberFormat('pt-BR', {maximumFractionDigits: 2});
  const date = options => new Intl.DateTimeFormat('pt-BR', {timeZone: 'America/Sao_Paulo', ...options});
  const fullDate = date({day:'2-digit', month:'2-digit', year:'numeric', hour:'2-digit', minute:'2-digit', second:'2-digit'});
  const ns = 'http://www.w3.org/2000/svg';
  const keyOf = s => s.site_id + '/' + s.sensor_id;
  const colorOf = s => palette[keys.indexOf(keyOf(s)) % palette.length];
  function svgNode(tag, attrs = {}, text) {
    const node = document.createElementNS(ns, tag);
    Object.entries(attrs).forEach(([k,v]) => node.setAttribute(k,v));
    if (text !== undefined) node.textContent = text;
    return node;
  }
  document.querySelectorAll('.chart').forEach(container => {
    const data = series.filter(s => s.field === container.dataset.field).map(s => ({...s, points:s.points.map((p,index) => ({...p, order:index+1, time:Date.parse(p.t)}))}));
    const card = container.closest('.chart-card');
    const legend = card.querySelector('.chart-legend');
    const caption = card.querySelector('.chart-caption');
    const controls = Object.fromEntries([...card.querySelectorAll('[data-chart-action]')].map(b => [b.dataset.chartAction,b]));
    if (!data.length) return;
    let hidden = new Set(), view = null, domain = null, mode = 'sequence';
    const coordinate = p => mode === 'sequence' ? p.order : p.time;
    const modeButtons = [...card.querySelectorAll('[data-chart-mode]')];
    modeButtons.forEach(button => {
      button.disabled=false;
      button.addEventListener('click',()=>{mode=button.dataset.chartMode;view=null;draw();});
    });
    const zoom = factor => {
      if (!domain) return;
      const current = view || domain, span = Math.min(domain[1]-domain[0], Math.max(mode==='sequence'?0.25:1000,(current[1]-current[0])*factor));
      const start = Math.max(domain[0],Math.min(domain[1]-span,(current[0]+current[1]-span)/2));
      view = span >= domain[1]-domain[0] ? null : [start,start+span];
      draw();
    };
    controls.in.addEventListener('click', () => zoom(0.5));
    controls.out.addEventListener('click', () => zoom(2));
    controls.reset.addEventListener('click', () => {view=null;draw();});
    controls.all.addEventListener('click', () => {hidden.clear();view=null;draw();});
    data.forEach(s => {
      const button = document.createElement('button');
      button.type='button';button.className='legend-series';button.dataset.series=keyOf(s);
      const swatch=document.createElement('i');swatch.className='legend-dot';swatch.style.background=colorOf(s);
      const label=document.createElement('span');label.textContent=names[s.site_id] || s.site_id;
      const sensor=document.createElement('small');sensor.textContent=s.sensor_id;
      label.append(sensor);button.append(swatch,label);legend.append(button);
      button.addEventListener('click', () => {
        if(hidden.has(keyOf(s)))hidden.delete(keyOf(s));else hidden.add(keyOf(s));
        view=null;draw();
      });
    });
    function draw() {
      container.replaceChildren();
      modeButtons.forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.chartMode===mode)));
      legend.querySelectorAll('button').forEach(b => {b.setAttribute('aria-pressed',String(!hidden.has(b.dataset.series)));b.title=hidden.has(b.dataset.series)?'Mostrar esta série':'Ocultar esta série';});
      const active = data.filter(s => !hidden.has(keyOf(s)));
      const all = active.flatMap(s => s.points.map(p => ({...p, axis:coordinate(p), series:s}))).sort((a,b) => a.axis-b.axis);
      for(const b of Object.values(controls))b.disabled=!all.length;
      controls.all.disabled=!hidden.size;
      if(!all.length){
        const message=document.createElement('p');message.className='chart-empty';message.textContent='Selecione um local na legenda para visualizar suas leituras.';
        container.append(message);caption.textContent='Todas as séries estão ocultas.';domain=null;return;
      }
      domain=[all[0].axis,all[all.length-1].axis];
      if(domain[0]===domain[1])domain=mode==='sequence'?[domain[0]-0.5,domain[1]+0.5]:[domain[0]-600000,domain[1]+600000];
      const [start,end]=view || domain;
      const visible=all.filter(p => p.axis>=start && p.axis<=end);
      const extent=visible.length?visible:all;
      let low=Math.min(...extent.map(p=>p.v)), high=Math.max(...extent.map(p=>p.v));
      const pad=(high-low)*0.16 || Math.max(Math.abs(low)*0.01,1);low-=pad;high+=pad;
      const width=Math.max(container.clientWidth,280),height=300,left=80,right=22,top=22,bottom=44;
      const x=t=>left+(t-start)/(end-start)*(width-left-right);
      const y=v=>height-bottom-(v-low)/(high-low)*(height-top-bottom);
      const at=xx=>start+(xx-left)/(width-left-right)*(end-start);
      const svg=svgNode('svg',{viewBox:`0 0 ${width} ${height}`,role:'img',tabindex:0,'aria-label':container.dataset.title+'. Arraste para ampliar; use as setas para percorrer as leituras.'});
      const clipId='plot-clip-'+container.dataset.field;
      const defs=svgNode('defs'),clip=svgNode('clipPath',{id:clipId});
      clip.append(svgNode('rect',{x:left,y:top,width:width-left-right,height:height-top-bottom}));defs.append(clip);svg.append(defs);
      svg.append(svgNode('rect',{x:left,y:top,width:width-left-right,height:height-top-bottom,rx:6,class:'plot-background'}));
      for(let i=0;i<=4;i++){
        const value=low+(high-low)*i/4, yy=y(value);
        svg.append(svgNode('line',{x1:left,x2:width-right,y1:yy,y2:yy,class:'grid-line'}));
        svg.append(svgNode('text',{x:left-10,y:yy+4,'text-anchor':'end'},number.format(value)));
      }
      const ticks=width<500?2:5;
      const axis=date(end-start<86400000?{hour:'2-digit',minute:'2-digit'}:end-start<3*86400000&&width>=500?{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}:{day:'2-digit',month:'2-digit'});
      const positions=mode==='sequence'?[...new Set(Array.from({length:ticks+1},(_,i)=>Math.round(start+(end-start)*i/ticks)))].filter(n=>n>=start&&n<=end):Array.from({length:ticks+1},(_,i)=>start+(end-start)*i/ticks);
      positions.forEach((instant,i)=>{
        const xx=x(instant);
        svg.append(svgNode('line',{x1:xx,x2:xx,y1:top,y2:height-bottom,class:'grid-vertical'}));
        svg.append(svgNode('text',{x:xx,y:height-15,'text-anchor':i===0?'start':i===positions.length-1?'end':'middle'},mode==='sequence'?'Leitura '+instant:axis.format(new Date(instant))));
      });
      svg.append(svgNode('path',{d:`M${left},${top}V${height-bottom}H${width-right}`,class:'chart-axis'}));
      const plot=svgNode('g',{'clip-path':`url(#${clipId})`});
      active.forEach(s=>{
        let previous=null;
        const path=s.points.map(p=>{const command=previous===null||(mode==='time'&&previous!==p.segment)?'M':'L';previous=p.segment;return `${command}${x(coordinate(p))},${y(p.v)}`;}).join(' ');
        plot.append(svgNode('path',{d:path,stroke:colorOf(s),class:'series-line','data-series':keyOf(s)}));
        s.points.filter(p=>coordinate(p)>=start && coordinate(p)<=end).forEach(p=>plot.append(svgNode('circle',{cx:x(coordinate(p)),cy:y(p.v),r:visible.length>150?2:3.5,fill:colorOf(s),class:'data-point','data-series':keyOf(s)})));
      });
      svg.append(plot);
      const cross=svgNode('g',{visibility:'hidden',class:'chart-crosshair'});
      const vertical=svgNode('line',{y1:top,y2:height-bottom}),marker=svgNode('circle',{r:6});cross.append(vertical,marker);svg.append(cross);
      const selection=svgNode('rect',{y:top,height:height-top-bottom,visibility:'hidden',class:'chart-selection'});svg.append(selection);
      const tooltip=document.createElement('div');tooltip.className='chart-tooltip';tooltip.hidden=true;tooltip.setAttribute('role','status');
      let chosen=0, dragging=null;
      const highlight=key=>plot.querySelectorAll('[data-series]').forEach(node=>{
        node.classList.toggle('series-muted',Boolean(key)&&node.dataset.series!==key);
        node.classList.toggle('series-focused',Boolean(key)&&node.dataset.series===key);
      });
      const show=point=>{
        if(!point)return;
        highlight(keyOf(point.series));
        tooltip.replaceChildren();
        const heading=document.createElement('strong');heading.className='tooltip-heading';heading.textContent=mode==='sequence'?'Leitura '+point.order+' · horários por local':fullDate.format(new Date(point.time));
        tooltip.append(heading);
        visible.filter(p=>p.axis===point.axis).slice(0,10).forEach(p=>{
          const row=document.createElement('div');row.className='tooltip-row';
          const dot=document.createElement('i');dot.className='legend-dot';dot.style.background=colorOf(p.series);
          const label=document.createElement('span');label.textContent=names[p.series.site_id]||p.series.site_id;
          const when=document.createElement('small');when.textContent=fullDate.format(new Date(p.time));label.append(when);
          const value=document.createElement('strong');value.textContent=number.format(p.v)+' '+container.dataset.unit;
          row.append(dot,label,value);tooltip.append(row);
        });
        tooltip.hidden=false;
        const tooltipWidth=Math.min(360,container.clientWidth-16);
        tooltip.style.width=tooltipWidth+'px';
        tooltip.style.left=Math.max(8,Math.min(container.clientWidth-tooltipWidth-8,x(point.axis)+18))+'px';tooltip.style.top='16px';
        vertical.setAttribute('x1',x(point.axis));vertical.setAttribute('x2',x(point.axis));marker.setAttribute('cx',x(point.axis));marker.setAttribute('cy',y(point.v));marker.setAttribute('fill',colorOf(point.series));cross.setAttribute('visibility','visible');
      };
      const position=event=>{const box=svg.getBoundingClientRect();return {x:Math.max(left,Math.min(width-right,(event.clientX-box.left)*width/box.width)),y:(event.clientY-box.top)*height/box.height};};
      const inspect=cursor=>{
        let distance=Infinity, nearest=null;
        visible.forEach((p,index)=>{const delta=(x(p.axis)-cursor.x)**2+(y(p.v)-cursor.y)**2;if(delta<distance){distance=delta;nearest=p;chosen=index;}});
        show(nearest);
      };
      svg.addEventListener('pointermove',event=>{
        const cursor=position(event);
        if(dragging!==null){selection.setAttribute('x',Math.min(dragging,cursor.x));selection.setAttribute('width',Math.abs(cursor.x-dragging));selection.setAttribute('visibility','visible');return;}
        inspect(cursor);
      });
      svg.addEventListener('pointerdown',event=>{
        if(event.pointerType==='touch'){inspect(position(event));return;}
        if(event.button!==0)return;
        dragging=position(event).x;tooltip.hidden=true;highlight(null);cross.setAttribute('visibility','hidden');svg.setPointerCapture(event.pointerId);
      });
      svg.addEventListener('pointerup',event=>{
        if(dragging===null)return;
        const finish=position(event).x, begin=dragging;dragging=null;selection.setAttribute('visibility','hidden');
        if(svg.hasPointerCapture(event.pointerId))svg.releasePointerCapture(event.pointerId);
        if(Math.abs(finish-begin)>12){view=[at(Math.min(begin,finish)),at(Math.max(begin,finish))];draw();}
        else inspect(position(event));
      });
      svg.addEventListener('pointercancel',()=>{dragging=null;selection.setAttribute('visibility','hidden');});
      svg.addEventListener('pointerleave',()=>{if(dragging===null){tooltip.hidden=true;highlight(null);cross.setAttribute('visibility','hidden');}});
      svg.addEventListener('focus',()=>show(visible[chosen]));
      svg.addEventListener('blur',()=>{tooltip.hidden=true;highlight(null);cross.setAttribute('visibility','hidden');});
      svg.addEventListener('keydown',event=>{
        if(event.key==='ArrowRight'||event.key==='ArrowLeft'){event.preventDefault();chosen=Math.max(0,Math.min(visible.length-1,chosen+(event.key==='ArrowRight'?1:-1)));show(visible[chosen]);}
        if(event.key==='Escape'){view=null;draw();}
      });
      container.append(svg,tooltip);
      controls.in.disabled=end-start<=(mode==='sequence'?0.25:1000);controls.out.disabled=!view;controls.reset.disabled=!view;
      caption.textContent=`${visible.length} pontos exibidos · ${mode==='sequence'?'Ordem de captura por local; posições iguais podem ter horários diferentes':fullDate.format(new Date(start))+' até '+fullDate.format(new Date(end))}${view?' · Zoom ativo':''}`;
    }
    draw();
    let lastWidth=container.clientWidth;
    new ResizeObserver(()=>{if(container.clientWidth!==lastWidth){lastWidth=container.clientWidth;draw();}}).observe(container);
  });
})();
