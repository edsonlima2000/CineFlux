/* Reusable deterministic helpers for CineFlux HTML/HyperFrames compositions. */
(function attachCineFluxEffects(global) {
  'use strict';

  function queryLocal(root, selector) {
    if (!root) return null;
    const idMatch = /^#([A-Za-z][A-Za-z0-9_-]*)$/.exec(selector);
    if (idMatch) {
      const candidates = root.querySelectorAll('[data-cf-original-id]');
      for (const candidate of candidates) {
        if (candidate.getAttribute('data-cf-original-id') === idMatch[1]) return candidate;
      }
    }
    return root.querySelector(selector);
  }

  function addKineticCaptions(timeline, mount, cues, options = {}) {
    const settings = {
      skin: 'kinetic',
      speaker: 'CONTROLE',
      bottom: 245,
      fontSize: 50,
      maxWidth: 950,
      textColor: '#f5f3ec',
      activeColor: '#caff62',
      activeTextColor: null,
      activeBackgroundColor: null,
      dimColor: 'rgba(245,243,236,.62)',
      highlightScale: 1.045,
      ...options,
    };
    const radioTransmission = settings.skin === 'radio-transmission';
    mount.replaceChildren();
    mount.classList.toggle('cf-captions-radio-stage', radioTransmission);
    if (radioTransmission) {
      mount.style.removeProperty('bottom');
      mount.style.removeProperty('width');
      mount.style.fontSize = `${settings.fontSize}px`;
      mount.style.setProperty('--cf-caption-radio-accent', settings.activeColor);
    } else {
      mount.style.bottom = `${settings.bottom}px`;
      mount.style.width = `${settings.maxWidth}px`;
      mount.style.fontSize = `${settings.fontSize}px`;
    }

    cues.forEach((cue, cueIndex) => {
      const box = document.createElement('div');
      const presentation = radioTransmission ? 'radio' : (cue.presentation || 'kinetic');
      box.className = `cf-caption cf-caption-${presentation}`;
      box.dataset.cue = String(cueIndex);
      let radioStatic = null;
      let radioLamp = null;
      if (radioTransmission) {
        const tab = document.createElement('div');
        tab.className = 'cf-caption-radio-tab';
        tab.setAttribute('data-layout-allow-overflow', '');
        tab.setAttribute('aria-label', `Transmissão de ${settings.speaker}`);
        const title = document.createElement('span');
        title.className = 'cf-caption-radio-title';
        title.textContent = `◉ TOWER · ${settings.speaker}`;
        tab.appendChild(title);
        if (settings.testLabel) {
          const label = document.createElement('span');
          label.className = 'cf-caption-radio-test';
          label.setAttribute('data-layout-ignore', '');
          label.textContent = settings.testLabel;
          tab.appendChild(label);
        }
        radioLamp = document.createElement('span');
        radioLamp.className = 'cf-caption-radio-lamp';
        radioLamp.setAttribute('aria-label', 'Transmissor inativo');
        tab.appendChild(radioLamp);
        box.appendChild(tab);
        radioStatic = document.createElement('span');
        radioStatic.className = 'cf-caption-radio-static';
        radioStatic.setAttribute('aria-hidden', 'true');
        box.appendChild(radioStatic);
      } else if (settings.testLabel && cueIndex === 0) {
        const label = document.createElement('span');
        label.className = 'cf-caption-effect-label';
        label.textContent = settings.testLabel;
        box.appendChild(label);
      }
      const line = document.createElement('span');
      line.className = 'cf-caption-line';
      cue.words.forEach((word, wordIndex) => {
        if (wordIndex) line.appendChild(document.createTextNode(' '));
        const span = document.createElement('span');
        span.className = 'cf-caption-word';
        span.textContent = word.text;
        line.appendChild(span);
      });
      box.appendChild(line);
      mount.appendChild(box);

      if (radioTransmission) {
        timeline.set(box, { autoAlpha: 0, visibility: 'hidden' }, 0);
      }
      timeline.set(box, { autoAlpha: 0, visibility: 'hidden' }, Math.max(0, cue.start));
      if (radioTransmission) {
        timeline.to(box, { autoAlpha: 1, duration: 0.025, ease: 'none' }, Math.max(0, cue.start));
        timeline.set(radioStatic, { opacity: 0 }, Math.max(0, cue.start));
        timeline.to(radioStatic, { opacity: 0.75, duration: 0.035, ease: 'steps(2)' }, Math.max(0, cue.start));
        timeline.to(radioStatic, { opacity: 0, duration: 0.125, ease: 'power2.out' }, Math.max(0, cue.start + 0.035));
        timeline.set(radioLamp, { backgroundColor: '#3a2a00', boxShadow: 'none' }, Math.max(0, cue.start));
        timeline.to(radioLamp, { backgroundColor: settings.activeColor, boxShadow: `0 0 14px ${settings.activeColor}`, duration: 0.01, ease: 'none' }, Math.max(0, cue.start));
        timeline.set(radioLamp, { backgroundColor: '#3a2a00', boxShadow: 'none' },
          Number.isFinite(cue.spokenEnd) ? cue.spokenEnd : cue.end);
      } else {
        timeline.fromTo(box,
          { autoAlpha: 0, y: 13, filter: 'blur(4px)' },
          { autoAlpha: 1, y: 0, filter: 'blur(0px)', duration: 0.16, ease: 'power2.out' },
          Math.max(0, cue.start - 0.04));
      }
      const wordNodes = [...box.querySelectorAll('.cf-caption-word')];
      cue.words.forEach((word, index) => {
        const node = wordNodes[index];
        if (radioTransmission) {
          const wordStart = index === 0 ? Math.max(0, cue.start) : Math.max(cue.start, word.start - 0.02);
          timeline.set(node, { autoAlpha: 0, y: 0, color: '#ffffff', borderBottomColor: 'transparent', scale: 1 }, Math.max(0, cue.start));
          timeline.to(node, { autoAlpha: 1, color: settings.activeColor, borderBottomColor: settings.activeColor, duration: 0.02, ease: 'none' }, wordStart);
          timeline.to(node, { color: '#ffffff', borderBottomColor: 'transparent', duration: 0.025, ease: 'none' },
            Math.min(cue.end, Math.max(word.end, wordStart + 0.06)));
        } else if (presentation === 'outline') {
          timeline.fromTo(node,
            { autoAlpha: 0, y: 9, scale: 0.97, transformOrigin: '50% 80%' },
            { autoAlpha: 1, y: 0, scale: settings.highlightScale, duration: 0.12, ease: 'power2.out' },
            Math.max(0, word.start));
          timeline.to(node, { scale: 1, duration: 0.10, ease: 'power1.out' },
            Math.min(cue.end, Math.max(word.end, word.start + 0.12)));
        } else {
          timeline.fromTo(node,
            { autoAlpha: 0, y: 9, color: settings.dimColor, scale: 0.97, transformOrigin: '50% 80%' },
            { autoAlpha: 1, y: 0, color: settings.activeTextColor || settings.activeColor,
              backgroundColor: settings.activeBackgroundColor || 'transparent',
              scale: settings.highlightScale, duration: 0.12, ease: 'power2.out' },
            Math.max(0, word.start));
          timeline.to(node,
            { color: settings.textColor, backgroundColor: 'transparent', scale: 1, duration: 0.10, ease: 'power1.out' },
            Math.min(cue.end, Math.max(word.end, word.start + 0.12)));
        }
      });
      const exitDuration = Math.min(0.15, Math.max(0.06, (cue.end - cue.start) * 0.22));
      timeline.to(box,
        { autoAlpha: 0, y: -7, duration: exitDuration, ease: 'power2.in' },
        Math.max(cue.start, cue.end - exitDuration));
      timeline.set(box, { autoAlpha: 0, visibility: 'hidden' }, cue.end);
    });
  }

  function addAnimatedCards(timeline, mount, cards, options = {}) {
    const settings = {
      start: 0.4,
      duration: 3.7,
      bottom: 350,
      stagger: 0.2,
      accent: '#caff62',
      testLabel: null,
      ...options,
    };
    mount.replaceChildren();
    mount.style.bottom = `${settings.bottom}px`;
    mount.style.setProperty('--cf-card-accent', settings.accent);

    if (settings.testLabel) {
      const label = document.createElement('div');
      label.className = 'cf-cards-effect-label';
      label.textContent = settings.testLabel;
      mount.appendChild(label);
    }
    const list = document.createElement('div');
    list.className = 'cf-cards-list';
    cards.forEach((card, index) => {
      const article = document.createElement('article');
      article.className = 'cf-animated-card';
      const number = document.createElement('span');
      number.className = 'cf-animated-card-index';
      number.textContent = String(index + 1).padStart(2, '0');
      const title = document.createElement('strong');
      title.className = 'cf-animated-card-title';
      title.textContent = card.title;
      const detail = document.createElement('span');
      detail.className = 'cf-animated-card-detail';
      detail.textContent = card.detail;
      article.append(number, title, detail);
      list.appendChild(article);
    });
    mount.appendChild(list);

    timeline.set(mount, { autoAlpha: 0, visibility: 'hidden' }, settings.start);
    timeline.fromTo(mount,
      { autoAlpha: 0, y: 20 },
      { autoAlpha: 1, y: 0, duration: 0.26, ease: 'power2.out' },
      settings.start);
    [...list.children].forEach((card, index) => {
      timeline.fromTo(card,
        { autoAlpha: 0, y: 28, scale: 0.94 },
        { autoAlpha: 1, y: 0, scale: 1, duration: 0.38, ease: 'back.out(1.35)' },
        settings.start + 0.12 + index * settings.stagger);
    });
    const exitStart = Math.max(settings.start, settings.start + settings.duration - 0.18);
    timeline.to(mount, { autoAlpha: 0, y: -8, duration: 0.16, ease: 'power1.in' }, exitStart);
    timeline.set(mount, { autoAlpha: 0, visibility: 'hidden' }, settings.start + settings.duration);
  }

  function addPhoneCounters(timeline, mount, stats, options = {}) {
    const settings = {
      start: 0.2,
      duration: 3.7,
      right: 42,
      bottom: 410,
      accent: '#caff62',
      testLabel: null,
      ...options,
    };
    mount.replaceChildren();
    mount.style.right = `${settings.right}px`;
    mount.style.bottom = `${settings.bottom}px`;
    mount.style.setProperty('--cf-phone-accent', settings.accent);

    const phone = document.createElement('article');
    phone.className = 'cf-phone-counters';
    phone.setAttribute('role', 'group');
    phone.setAttribute('aria-label', 'Celular com contadores animados');
    const screen = document.createElement('div');
    screen.className = 'cf-phone-screen';
    const notch = document.createElement('div');
    notch.className = 'cf-phone-notch';
    notch.setAttribute('aria-hidden', 'true');
    const header = document.createElement('div');
    header.className = 'cf-phone-header';
    const app = document.createElement('strong');
    app.textContent = 'FLUXO';
    const live = document.createElement('span');
    live.textContent = 'DADOS';
    header.append(app, live);

    if (settings.testLabel) {
      const label = document.createElement('div');
      label.className = 'cf-phone-test-label';
      label.textContent = settings.testLabel;
      screen.appendChild(label);
    }
    const title = document.createElement('h2');
    title.className = 'cf-phone-title';
    title.textContent = 'PROGRESSO';
    const rows = document.createElement('div');
    rows.className = 'cf-phone-counter-list';
    const counters = [];
    stats.forEach((stat) => {
      const row = document.createElement('div');
      row.className = 'cf-phone-counter-row';
      const label = document.createElement('span');
      label.className = 'cf-phone-counter-label';
      label.textContent = stat.label;
      const value = document.createElement('strong');
      value.className = 'cf-phone-counter-value';
      value.textContent = `0${stat.suffix || ''}`;
      row.append(label, value);
      rows.appendChild(row);
      counters.push({ row, value, target: Number(stat.value), suffix: stat.suffix || '' });
    });
    const footer = document.createElement('div');
    footer.className = 'cf-phone-footer';
    footer.textContent = 'DADOS ATUAIS';
    screen.append(notch, header, title, rows, footer);
    phone.appendChild(screen);
    mount.appendChild(phone);

    const start = Number(settings.start);
    const duration = Number(settings.duration);
    timeline.set(mount, { autoAlpha: 0, visibility: 'hidden' }, start);
    timeline.fromTo(mount,
      { autoAlpha: 0, x: 34, rotationY: -12, scale: 0.94, transformOrigin: '100% 50%' },
      { autoAlpha: 1, x: 0, rotationY: 0, scale: 1, duration: 0.34, ease: 'power3.out' },
      start);
    counters.forEach((counter, index) => {
      const rowAt = start + 0.42 + index * 0.18;
      timeline.fromTo(counter.row,
        { autoAlpha: 0, y: 14 },
        { autoAlpha: 1, y: 0, duration: 0.2, ease: 'power2.out' },
        rowAt);
      const valueState = { current: 0 };
      timeline.to(valueState, {
        current: counter.target,
        duration: Math.min(0.92, duration * 0.35),
        ease: 'power2.out',
        onUpdate: () => {
          counter.value.textContent = `${Math.round(valueState.current).toLocaleString('pt-BR')}${counter.suffix}`;
        },
      }, rowAt + 0.04);
    });
    const exitAt = Math.max(start, start + duration - 0.22);
    timeline.to(mount, { autoAlpha: 0, x: 18, duration: 0.18, ease: 'power1.in' }, exitAt);
    timeline.set(mount, { autoAlpha: 0, visibility: 'hidden' }, start + duration);
  }

  function addAudioReactiveVisualizer(timeline, mount, options = {}) {
    const settings = {
      start: 0,
      duration: 1,
      frameRate: 30,
      frames: [],
      ecgCues: [],
      colorOnStates: null,
      right: 50,
      bottom: 100,
      width: 980,
      height: 320,
      ...options,
    };
    if (!timeline || !mount || !Array.isArray(settings.frames) || !settings.frames.length) {
      throw new Error('audio-reactive-visualizer requires a timeline, mount, and precomputed audio frames');
    }
    if (settings.frames.some((frame) => !Array.isArray(frame.bars) || frame.bars.length !== 30)) {
      throw new Error('audio-reactive-visualizer requires exactly 30 energy bars per frame');
    }
    mount.replaceChildren();
    Object.assign(mount.style, {
      position: 'absolute',
      right: `${settings.right}px`,
      bottom: `${settings.bottom}px`,
      width: `${settings.width}px`,
      height: `${settings.height}px`,
      zIndex: '6',
      pointerEvents: 'none',
      opacity: '0',
      visibility: 'hidden',
      boxSizing: 'border-box',
    });

    const panel = document.createElement('article');
    Object.assign(panel.style, {
      width: '100%',
      height: '100%',
      boxSizing: 'border-box',
      padding: '14px 18px 12px',
      border: '1px solid rgba(245,243,236,.58)',
      borderLeft: '7px solid #caff62',
      borderRadius: '12px',
      background: 'rgba(8,14,18,.90)',
      color: '#f5f3ec',
      boxShadow: '0 12px 34px rgba(0,0,0,.42)',
      display: 'flex',
      flexDirection: 'column',
      justifyContent: 'space-between',
      fontFamily: 'Inter, Arial, sans-serif',
    });
    panel.setAttribute('role', 'group');
    panel.setAttribute('aria-label', 'Visualizador de energia real da voz e ECG ilustrativo');

    const header = document.createElement('header');
    Object.assign(header.style, { display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '14px', minHeight: '25px' });
    const heading = document.createElement('strong');
    heading.textContent = 'ESPECTRO DA VOZ';
    Object.assign(heading.style, { fontSize: '21px', lineHeight: '1', letterSpacing: '.075em', fontWeight: '900' });
    const source = document.createElement('span');
    source.textContent = '30 BANDAS · ENERGIA LOCAL';
    Object.assign(source.style, { color: '#caff62', font: '800 15px/1 ui-monospace, Consolas, monospace', letterSpacing: '.035em' });
    header.append(heading, source);

    const ns = 'http://www.w3.org/2000/svg';
    const spectrum = document.createElementNS(ns, 'svg');
    spectrum.setAttribute('viewBox', '0 0 900 116');
    spectrum.setAttribute('preserveAspectRatio', 'none');
    Object.assign(spectrum.style, { display: 'block', width: '100%', height: '116px', overflow: 'visible' });
    const spectrumBaseline = document.createElementNS(ns, 'line');
    spectrumBaseline.setAttribute('x1', '26');
    spectrumBaseline.setAttribute('x2', '874');
    spectrumBaseline.setAttribute('y1', '105');
    spectrumBaseline.setAttribute('y2', '105');
    spectrumBaseline.setAttribute('stroke', 'rgba(245,243,236,.22)');
    spectrumBaseline.setAttribute('stroke-width', '2');
    spectrum.appendChild(spectrumBaseline);
    const colors = ['#caff62', '#64d9f2', '#ff5fa2'];
    const bars = [];
    for (let index = 0; index < 30; index += 1) {
      const bar = document.createElementNS(ns, 'rect');
      bar.setAttribute('x', String(35 + index * 28));
      bar.setAttribute('y', '102');
      bar.setAttribute('width', '18');
      bar.setAttribute('height', '3');
      bar.setAttribute('rx', '5');
      bar.setAttribute('fill', colors[Math.floor(index / 10)]);
      bar.setAttribute('opacity', '0.94');
      spectrum.appendChild(bar);
      bars.push({ node: bar, color: colors[Math.floor(index / 10)] });
    }

    const ecgHeader = document.createElement('div');
    Object.assign(ecgHeader.style, { display: 'flex', justifyContent: 'space-between', alignItems: 'center', minHeight: '19px', gap: '12px' });
    const ecgTitle = document.createElement('strong');
    ecgTitle.textContent = 'ECG VISUAL · CUES LOCAIS';
    Object.assign(ecgTitle.style, { color: '#ffd84d', font: '900 14px/1 ui-monospace, Consolas, monospace', letterSpacing: '.07em' });
    const activeCue = document.createElement('span');
    activeCue.textContent = 'CALMA';
    Object.assign(activeCue.style, { color: '#caff62', font: '800 14px/1 ui-monospace, Consolas, monospace', letterSpacing: '.04em' });
    ecgHeader.append(ecgTitle, activeCue);

    const ecg = document.createElementNS(ns, 'svg');
    ecg.setAttribute('viewBox', '0 0 900 62');
    ecg.setAttribute('preserveAspectRatio', 'none');
    Object.assign(ecg.style, { display: 'block', width: '100%', height: '62px', overflow: 'visible' });
    const ecgBaseline = document.createElementNS(ns, 'line');
    ecgBaseline.setAttribute('x1', '26');
    ecgBaseline.setAttribute('x2', '874');
    ecgBaseline.setAttribute('y1', '31');
    ecgBaseline.setAttribute('y2', '31');
    ecgBaseline.setAttribute('stroke', 'rgba(245,243,236,.18)');
    ecgBaseline.setAttribute('stroke-width', '1.5');
    const ecgPath = document.createElementNS(ns, 'path');
    ecgPath.setAttribute('fill', 'none');
    ecgPath.setAttribute('stroke', '#caff62');
    ecgPath.setAttribute('stroke-width', '3.2');
    ecgPath.setAttribute('stroke-linecap', 'round');
    ecgPath.setAttribute('stroke-linejoin', 'round');
    ecg.append(ecgBaseline, ecgPath);

    const footer = document.createElement('footer');
    footer.textContent = 'ECG ILUSTRATIVO · NÃO É MEDIÇÃO CARDÍACA';
    Object.assign(footer.style, { color: 'rgba(245,243,236,.76)', font: '800 12px/1 ui-monospace, Consolas, monospace', letterSpacing: '.055em' });
    panel.append(header, spectrum, ecgHeader, ecg, footer);
    mount.appendChild(panel);

    const cueAt = (time) => settings.ecgCues.find((cue) => time >= Number(cue.start) && time < Number(cue.end));
    const stateColors = { calm: '#caff62', tension: '#ffd84d', erratic: '#ff445d', flatline: '#ff445d', recovery: '#64d9f2' };
    const rates = { calm: 0.88, tension: 1.22, erratic: 1.74, flatline: 0, recovery: 0.78 };
    const amplitudes = { calm: 0.62, tension: 0.82, erratic: 0.94, flatline: 0, recovery: 0.54 };
    const gaussian = (value, center, width) => Math.exp(-Math.pow((value - center) / width, 2));
    const makeEcgPath = (time) => {
      const points = [];
      const viewSeconds = 1.5;
      const sampleCount = 121;
      for (let index = 0; index < sampleCount; index += 1) {
        const fraction = index / (sampleCount - 1);
        const sampleTime = time - viewSeconds + fraction * viewSeconds;
        const cue = cueAt(sampleTime);
        const state = cue?.state || 'calm';
        const rate = rates[state] ?? rates.calm;
        let signal = 0;
        if (rate > 0 && sampleTime >= 0) {
          const phase = (sampleTime * rate) % 1;
          signal = 0.16 * gaussian(phase, 0.16, 0.05)
            - 0.20 * gaussian(phase, 0.29, 0.018)
            + 1.00 * gaussian(phase, 0.32, 0.014)
            - 0.28 * gaussian(phase, 0.35, 0.022)
            + 0.34 * gaussian(phase, 0.56, 0.09);
          signal *= amplitudes[state] ?? amplitudes.calm;
        }
        const x = 26 + fraction * 848;
        const y = 31 - signal * 24;
        points.push(`${index === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`);
      }
      return points.join(' ');
    };
    const playhead = { progress: 0 };
    const sync = () => {
      const elapsed = Math.max(0, Math.min(settings.duration, playhead.progress * settings.duration));
      const framePosition = Math.min(settings.frames.length - 1, (elapsed / settings.duration) * settings.frames.length);
      const lower = Math.floor(framePosition);
      const upper = Math.min(settings.frames.length - 1, lower + 1);
      const amount = framePosition - lower;
      const cue = cueAt(elapsed);
      const barsFlatlined = cue?.state === 'flatline';
      const colorized = !Array.isArray(settings.colorOnStates) || settings.colorOnStates.includes(cue?.state);
      for (let index = 0; index < bars.length; index += 1) {
        const a = Number(settings.frames[lower].bars[index]);
        const b = Number(settings.frames[upper].bars[index]);
        const value = Math.max(0, Math.min(1, a + (b - a) * amount));
        const height = barsFlatlined ? 3 : 3 + value * 79;
        bars[index].node.setAttribute('y', String(105 - height));
        bars[index].node.setAttribute('height', String(height));
        bars[index].node.setAttribute('fill', colorized ? bars[index].color : '#9aa0a6');
      }
      const state = cue?.state || 'calm';
      activeCue.textContent = cue?.label || state.toUpperCase();
      activeCue.style.color = stateColors[state] || stateColors.calm;
      ecgPath.setAttribute('stroke', stateColors[state] || stateColors.calm);
      ecgPath.setAttribute('d', makeEcgPath(elapsed));
    };
    sync();
    timeline.set(mount, { autoAlpha: 0 }, settings.start);
    timeline.fromTo(mount,
      { autoAlpha: 0, y: 14 },
      { autoAlpha: 1, y: 0, duration: 0.22, ease: 'power2.out' },
      settings.start);
    timeline.to(playhead, { progress: 1, duration: settings.duration, ease: 'none', onUpdate: sync }, settings.start);
    timeline.to(mount, { autoAlpha: 0, duration: 0.16, ease: 'power1.in' }, settings.start + settings.duration - 0.16);
    timeline.set(mount, { autoAlpha: 0 }, settings.start + settings.duration);
  }

  function addKineticStamp(timeline, mount, options = {}) {
    const settings = {
      start: 1.15,
      duration: 1.7,
      left: 50,
      top: 67,
      rotation: -8,
      accent: '#ff445d',
      stampText: 'CARIMBO ANIMADO',
      effectLabel: null,
      testLabel: null,
      ...options,
    };
    mount.replaceChildren();
    const stamp = document.createElement('div');
    stamp.className = 'cf-kinetic-stamp';
    stamp.style.left = `${settings.left}%`;
    stamp.style.top = `${settings.top}%`;
    stamp.style.setProperty('--cf-stamp-accent', settings.accent);
    if (settings.effectLabel) stamp.dataset.effectLabel = settings.effectLabel;
    stamp.setAttribute('aria-label', settings.stampText);

    const ink = document.createElement('div');
    ink.className = 'cf-kinetic-stamp-ink';
    const text = document.createElement('strong');
    text.className = 'cf-kinetic-stamp-text';
    text.textContent = settings.stampText;
    ink.appendChild(text);
    if (settings.testLabel) {
      const label = document.createElement('span');
      label.className = 'cf-kinetic-stamp-test';
      label.textContent = settings.testLabel;
      ink.appendChild(label);
    }
    stamp.appendChild(ink);
    mount.appendChild(stamp);

    const start = Number(settings.start);
    const duration = Number(settings.duration);
    timeline.fromTo(stamp,
      { autoAlpha: 0, scale: 1.65, rotation: Number(settings.rotation) - 7, xPercent: -50, yPercent: -50 },
      { autoAlpha: 1, scale: 0.93, rotation: Number(settings.rotation) + 2, duration: 0.17, ease: 'power4.in' },
      start);
    timeline.to(stamp,
      { scale: 1.06, rotation: Number(settings.rotation) - 1, duration: 0.14, ease: 'back.out(2.4)' },
      start + 0.17);
    timeline.to(stamp,
      { scale: 1, rotation: Number(settings.rotation), duration: 0.14, ease: 'power2.out' },
      start + 0.31);
    const exitAt = start + duration - 0.18;
    if (exitAt > start + 0.45) {
      timeline.to(stamp, { autoAlpha: 0, y: -8, duration: 0.18, ease: 'power1.in' }, exitAt);
    }
    timeline.set(stamp, { autoAlpha: 0, visibility: 'hidden' }, start + duration);
  }

  function addWhipPanBurst(timeline, video, mount, options = {}) {
    const settings = {
      direction: 'right',
      start: 1.8,
      duration: 0.72,
      intensity: 120,
      blurRadius: 16,
      clipDuration: 4.5,
      testLabel: null,
      ...options,
    };
    const sign = settings.direction === 'left' ? -1 : 1;
    const start = Number(settings.start);
    const duration = Number(settings.duration);
    const intensity = Number(settings.intensity);
    const blur = Number(settings.blurRadius);
    video.style.transformOrigin = '50% 50%';
    mount.replaceChildren();
    if (settings.testLabel) {
      const label = document.createElement('div');
      label.className = 'cf-whip-pan-label';
      label.textContent = settings.testLabel;
      mount.appendChild(label);
      const labelStart = Math.max(0, start - 0.62);
      const labelEnd = Math.min(Number(settings.clipDuration), start + duration + 0.72, labelStart + 2.8);
      timeline.fromTo(label,
        { autoAlpha: 0, y: -10 },
        { autoAlpha: 1, y: 0, duration: 0.18, ease: 'power2.out' },
        labelStart);
      timeline.to(label,
        { autoAlpha: 0, y: -6, duration: 0.18, ease: 'power1.in' },
        Math.max(labelStart + 0.2, labelEnd - 0.18));
    }
    const run = duration * 0.28;
    const coast = duration * 0.14;
    const returnAt = start + run + coast;
    timeline.fromTo(video,
      { x: 0, scale: 1, skewX: 0, filter: 'blur(0px)' },
      { x: sign * intensity, scale: 1.2, skewX: sign * 8, filter: `blur(${blur}px)`, duration: run, ease: 'power4.in' },
      start);
    timeline.to(video,
      { x: sign * intensity * 0.34, scale: 1.13, skewX: sign * 3, filter: `blur(${blur * 0.55}px)`, duration: coast, ease: 'none' },
      start + run);
    timeline.to(video,
      { x: 0, scale: 1, skewX: 0, filter: 'blur(0px)', duration: Math.max(0.12, duration - run - coast), ease: 'expo.out' },
      returnAt);
  }

  function addFloatingNotifications(timeline, mount, items, options = {}) {
    const settings = {
      start: 0,
      duration: 2.5,
      bottom: 350,
      corner: 'right',
      accent: '#caff62',
      testLabel: null,
      ...options,
    };
    mount.replaceChildren();
    mount.className = `cf-notifications cf-notifications-${settings.corner}`;
    mount.style.bottom = `${settings.bottom}px`;
    mount.style.setProperty('--cf-notification-accent', settings.accent);

    items.forEach((item, index) => {
      const article = document.createElement('article');
      article.className = 'cf-notification';
      if (settings.testLabel) {
        const label = document.createElement('span');
        label.className = 'cf-notification-effect-label';
        label.textContent = settings.testLabel;
        article.appendChild(label);
      }
      const marker = document.createElement('span');
      marker.className = 'cf-notification-marker';
      marker.textContent = '↗';
      const copy = document.createElement('div');
      copy.className = 'cf-notification-copy';
      const kicker = document.createElement('span');
      kicker.className = 'cf-notification-kicker';
      kicker.textContent = item.kicker;
      const title = document.createElement('strong');
      title.className = 'cf-notification-title';
      title.textContent = item.title;
      const detail = document.createElement('span');
      detail.className = 'cf-notification-detail';
      detail.textContent = item.detail;
      copy.append(kicker, title, detail);
      const indexBadge = document.createElement('span');
      indexBadge.className = 'cf-notification-index';
      indexBadge.textContent = String(index + 1).padStart(2, '0');
      article.append(marker, copy, indexBadge);
      mount.appendChild(article);

      const at = settings.start + Number(item.startOffset);
      const duration = Number(item.duration);
      const exitDuration = Math.min(0.22, Math.max(0.12, duration * 0.18));
      timeline.set(article, { autoAlpha: 0, visibility: 'hidden' }, at);
      timeline.fromTo(article,
        { x: 112, y: 26, scale: 0.94, autoAlpha: 0 },
        { x: 0, y: 0, scale: 1, autoAlpha: 1, duration: Math.min(0.42, duration * 0.35), ease: 'back.out(1.45)' },
        at);
      timeline.to(article,
        { x: settings.corner === 'right' ? 70 : -70, autoAlpha: 0, duration: exitDuration, ease: 'power2.in' },
        at + duration - exitDuration);
      timeline.set(article, { autoAlpha: 0, visibility: 'hidden' }, at + duration);
    });
  }

  function addCss3dCard(timeline, mount, content, options = {}) {
    const settings = {
      start: 0.35,
      duration: 3.7,
      bottom: 500,
      perspective: 900,
      rotationX: 22,
      rotationY: 58,
      depth: 44,
      behindSubject: false,
      anchorX: 50,
      anchorY: 50,
      testLabel: null,
      ...options,
    };
    mount.replaceChildren();
    mount.classList.toggle('cf-css3d-behind-subject', settings.behindSubject === true);
    mount.style.bottom = settings.behindSubject ? 'auto' : `${settings.bottom}px`;
    if (settings.behindSubject) mount.style.top = `${settings.anchorY}%`;
    else mount.style.removeProperty('top');
    mount.style.perspective = `${settings.perspective}px`;

    const card = document.createElement('article');
    card.className = 'cf-css3d-card';
    card.style.left = `${settings.anchorX}%`;
    if (settings.behindSubject) {
      card.setAttribute('data-layout-allow-overflow', 'intentional bounds of the rotating CSS 3D panel');
    }
    card.setAttribute('role', 'group');
    card.setAttribute('aria-label', 'Cartão animado com perspectiva CSS');
    const back = document.createElement('div');
    back.className = 'cf-css3d-back';
    back.style.transform = `translate3d(22px,18px,-${settings.depth}px)`;
    const face = document.createElement('div');
    face.className = 'cf-css3d-face';
    face.style.transform = `translateZ(${Math.max(12, Math.round(settings.depth * 0.45))}px)`;

    if (settings.testLabel && !settings.behindSubject) {
      const label = document.createElement('span');
      label.className = 'cf-css3d-test-label';
      if (settings.behindSubject) label.setAttribute('data-layout-allow-occlusion', 'intentional CSS 3D card behind subject matte');
      label.textContent = settings.testLabel;
      mount.appendChild(label);
    }
    const kicker = document.createElement('span');
    kicker.className = 'cf-css3d-kicker';
    if (settings.behindSubject) kicker.setAttribute('data-layout-allow-occlusion', 'intentional CSS 3D card behind subject matte');
    kicker.textContent = content.kicker;
    const title = document.createElement('strong');
    title.className = 'cf-css3d-title';
    if (settings.behindSubject) title.setAttribute('data-layout-allow-occlusion', 'intentional CSS 3D card behind subject matte');
    title.textContent = content.title;
    const accent = document.createElement('strong');
    accent.className = 'cf-css3d-accent';
    if (settings.behindSubject) accent.setAttribute('data-layout-allow-occlusion', 'intentional CSS 3D card behind subject matte');
    accent.textContent = content.accentLine;
    const footer = document.createElement('span');
    footer.className = 'cf-css3d-footer';
    if (settings.behindSubject) footer.setAttribute('data-layout-allow-occlusion', 'intentional CSS 3D card behind subject matte');
    footer.textContent = content.footer;
    face.append(kicker, title, accent, footer);
    card.append(back, face);
    mount.appendChild(card);

    const phaseIn = settings.duration * 0.17;
    const phaseCounter = settings.duration * 0.06;
    const phaseSettle = settings.duration * 0.07;
    const counterAt = settings.start + phaseIn;
    const settleAt = counterAt + phaseCounter * 2;
    const exitAt = settings.start + settings.duration - 0.2;
    timeline.set(mount, { autoAlpha: 0, visibility: 'hidden' }, settings.start);
    timeline.fromTo(mount,
      { autoAlpha: 0 },
      { autoAlpha: 1, duration: 0.12, ease: 'none' },
      settings.start);
    timeline.set(card,
      { autoAlpha: 0, rotationX: settings.rotationX, rotationY: settings.rotationY, rotationZ: -7, z: -150, scale: 0.78, x: 0, y: 16 },
      settings.start);
    timeline.to(card,
      { autoAlpha: 1, rotationX: -10, rotationY: 20, rotationZ: 3, z: 0, scale: 1, x: 0, y: 0, duration: phaseIn, ease: 'power3.out' },
      settings.start);
    timeline.to(card,
      { rotationX: 7, rotationY: -13, rotationZ: -2, y: -10, duration: phaseCounter, ease: 'sine.inOut' },
      counterAt);
    timeline.to(card,
      { rotationX: -3, rotationY: 7, rotationZ: 1, y: 5, duration: phaseCounter, ease: 'sine.inOut' },
      counterAt + phaseCounter);
    timeline.to(card,
      { rotationX: 0, rotationY: 0, rotationZ: 0, x: 0, y: 0, duration: phaseSettle, ease: 'power2.out' },
      settleAt);
    timeline.to(card,
      { autoAlpha: 0, scale: 0.97, y: -10, duration: 0.2, ease: 'power1.in' },
      exitAt);
    timeline.set(mount, { autoAlpha: 0, visibility: 'hidden' }, settings.start + settings.duration);
  }

  function addFullFrameGlassSlab(timeline, videoStage, gridMount, options = {}) {
    const settings = {
      start: 0.2,
      duration: 4,
      perspective: 1600,
      rotationX: 16,
      rotationY: -24,
      rotationZ: -2,
      scale: 0.76,
      ...options,
    };
    const root = document.getElementById('root');
    root.classList.add('cf-full-frame-glass-active');
    root.style.perspective = `${settings.perspective}px`;
    gridMount.replaceChildren();
    const wall = document.createElement('div');
    wall.className = 'cf-full-frame-glass-wall';
    const floor = document.createElement('div');
    floor.className = 'cf-full-frame-glass-floor';
    floor.setAttribute('data-layout-allow-overflow', 'intentional CSS grid floor extending beyond the frame');
    const horizon = document.createElement('div');
    horizon.className = 'cf-full-frame-glass-horizon';
    gridMount.append(wall, floor, horizon);

    videoStage.style.transformStyle = 'preserve-3d';
    videoStage.style.transformOrigin = '50% 50%';
    const overlay = document.createElement('div');
    overlay.className = 'cf-full-frame-glass-overlay';
    overlay.setAttribute('aria-hidden', 'true');
    const glint = document.createElement('div');
    glint.className = 'cf-full-frame-glass-glint';
    glint.setAttribute('data-layout-allow-overflow', 'intentional moving glass reflection');
    overlay.appendChild(glint);
    videoStage.appendChild(overlay);

    const enterAt = settings.start + 0.18;
    const enterDuration = Math.min(0.55, settings.duration * 0.2);
    const returnAt = settings.start + settings.duration - Math.min(0.82, settings.duration * 0.22);
    const returnDuration = Math.min(0.66, settings.duration * 0.2);
    timeline.set(videoStage, {
      x: 0, y: 0, z: 0, scale: 1, rotationX: 0, rotationY: 0, rotationZ: 0,
      transformOrigin: '50% 50%', autoAlpha: 1,
    }, settings.start);
    timeline.set(gridMount, { autoAlpha: 0 }, settings.start);
    timeline.set(overlay, { autoAlpha: 0 }, settings.start);
    timeline.to(gridMount, { autoAlpha: 1, duration: 0.22, ease: 'power1.out' }, settings.start);
    timeline.to(videoStage, {
      scale: settings.scale,
      rotationX: settings.rotationX,
      rotationY: settings.rotationY,
      rotationZ: settings.rotationZ,
      z: -110,
      duration: enterDuration,
      ease: 'power3.inOut',
    }, enterAt);
    timeline.to(overlay, { autoAlpha: 1, duration: 0.18, ease: 'none' }, enterAt + 0.12);
    timeline.fromTo(glint,
      { xPercent: -145, autoAlpha: 0.2 },
      { xPercent: 330, autoAlpha: 0.9, duration: Math.min(0.72, settings.duration * 0.24), ease: 'power1.inOut' },
      enterAt + enterDuration + 0.12);
    timeline.to(videoStage, {
      x: 0, y: 0, z: 0, scale: 1, rotationX: 0, rotationY: 0, rotationZ: 0,
      duration: returnDuration,
      ease: 'power3.inOut',
    }, returnAt);
    timeline.to(overlay, { autoAlpha: 0, duration: 0.3, ease: 'power1.out' }, returnAt + 0.1);
    timeline.to(gridMount, { autoAlpha: 0, duration: 0.34, ease: 'power1.out' }, returnAt + 0.1);
    timeline.set(videoStage, {
      x: 0, y: 0, z: 0, scale: 1, rotationX: 0, rotationY: 0, rotationZ: 0,
      transformOrigin: '50% 50%', autoAlpha: 1,
    }, settings.start + settings.duration);
  }

  function addEditorialHeadline(timeline, mount, content, options = {}) {
    const settings = {
      start: 0.18,
      duration: 4.15,
      bottom: 250,
      accent: '#caff62',
      testLabel: null,
      ...options,
    };
    mount.replaceChildren();
    mount.style.paddingBottom = `${settings.bottom}px`;

    const paper = document.createElement('article');
    paper.className = 'cf-editorial-paper';
    paper.setAttribute('role', 'group');
    paper.setAttribute('aria-label', 'Manchete editorial animada');
    paper.style.setProperty('--cf-editorial-accent', settings.accent);

    if (settings.testLabel) {
      const label = document.createElement('span');
      label.className = 'cf-editorial-test-label';
      label.textContent = settings.testLabel;
      paper.appendChild(label);
    }

    const section = document.createElement('span');
    section.className = 'cf-editorial-section';
    section.textContent = content.section;
    const masthead = document.createElement('div');
    masthead.className = 'cf-editorial-masthead';
    const mastheadName = document.createElement('strong');
    mastheadName.textContent = content.masthead;
    const mastheadMark = document.createElement('span');
    mastheadMark.className = 'cf-editorial-mark';
    mastheadMark.setAttribute('aria-hidden', 'true');
    masthead.append(mastheadName, mastheadMark);

    const headline = document.createElement('strong');
    headline.className = 'cf-editorial-headline';
    headline.setAttribute('aria-label', content.headline);
    const headlineWords = [];
    const words = String(content.headline).trim().split(/\s+/);
    let splitAt = 0;
    if (words.length > 1) {
      let bestBalance = Number.POSITIVE_INFINITY;
      for (let index = 1; index < words.length; index += 1) {
        const leftLength = words.slice(0, index).join(' ').length;
        const rightLength = words.slice(index).join(' ').length;
        const balance = Math.abs(leftLength - rightLength);
        if (balance < bestBalance) {
          bestBalance = balance;
          splitAt = index;
        }
      }
    }
    const lineStarts = splitAt ? [0, splitAt] : [0];
    const lineNodes = lineStarts.map(() => {
      const line = document.createElement('span');
      line.className = 'cf-editorial-headline-line';
      headline.appendChild(line);
      return line;
    });
    words.forEach((word, index) => {
      const lineIndex = splitAt && index >= splitAt ? 1 : 0;
      if (index !== lineStarts[lineIndex]) lineNodes[lineIndex].appendChild(document.createTextNode(' '));
      const wordNode = document.createElement('span');
      wordNode.className = 'cf-editorial-word';
      wordNode.textContent = word;
      headlineWords.push(wordNode);
      lineNodes[lineIndex].appendChild(wordNode);
    });

    const deck = document.createElement('p');
    deck.className = 'cf-editorial-deck';
    deck.textContent = content.deck;
    const rule = document.createElement('span');
    rule.className = 'cf-editorial-rule';
    const progress = document.createElement('span');
    progress.className = 'cf-editorial-progress';
    const progressFill = document.createElement('span');
    progressFill.className = 'cf-editorial-progress-fill';
    progress.appendChild(progressFill);
    paper.append(section, masthead, headline, deck, rule, progress);
    mount.appendChild(paper);

    const exitAt = settings.start + settings.duration - 0.22;
    timeline.fromTo(mount,
      { opacity: 0 },
      { opacity: 1, duration: 0.08, ease: 'none' },
      settings.start);
    timeline.fromTo(paper,
      { y: 34, rotation: -0.35, opacity: 0 },
      { y: 0, rotation: 0, opacity: 1, duration: 0.34, ease: 'power2.out' },
      settings.start);
    timeline.fromTo(section,
      { x: -18, opacity: 0 },
      { x: 0, opacity: 1, duration: 0.24, ease: 'power3.out' },
      settings.start + 0.18);
    timeline.fromTo(masthead,
      { scaleX: 0.84, opacity: 0, transformOrigin: 'left center' },
      { scaleX: 1, opacity: 1, duration: 0.3, ease: 'power2.out' },
      settings.start + 0.31);
    timeline.fromTo(headlineWords,
      { y: 26, opacity: 0 },
      { y: 0, opacity: 1, duration: 0.42, stagger: 0.08, ease: 'power3.out' },
      settings.start + 0.54);
    timeline.fromTo(deck,
      { y: 18, opacity: 0 },
      { y: 0, opacity: 1, duration: 0.3, ease: 'power2.out' },
      settings.start + 0.78);
    timeline.fromTo(progressFill,
      { scaleX: 0 },
      { scaleX: 1, duration: Math.max(0.25, settings.duration - 0.56), ease: 'none' },
      settings.start + 0.28);
    timeline.to(paper,
      { y: -8, opacity: 0, duration: 0.2, ease: 'power1.in' },
      exitAt);
    timeline.to(mount,
      { opacity: 0, duration: 0.02, ease: 'none' },
      settings.start + settings.duration - 0.02);
  }

  function addOrbitAnimation(timeline, mount, options = {}) {
    const settings = {
      start: 0.28,
      duration: 3.7,
      center: { x: 540, y: 1300 },
      radius: 360,
      startAngle: -150,
      turns: 1.5,
      rotorTurns: 2,
      centerLabel: 'ROTOR',
      caption: 'ELEMENTO EM ÓRBITA',
      bottom: 118,
      items: [{ label: 'ÓRBITA', accent: '#ffd970' }],
      testLabel: null,
      ...options,
    };
    const center = settings.center;
    const radius = Number(settings.radius);
    mount.replaceChildren();

    const stage = document.createElement('div');
    stage.className = 'cf-orbit-composition';
    stage.style.width = `${radius * 2}px`;
    stage.style.height = `${radius * 2}px`;
    stage.style.left = `${Number(center.x) - radius}px`;
    stage.style.top = `${Number(center.y) - radius}px`;
    mount.appendChild(stage);

    const track = document.createElement('div');
    track.className = 'cf-orbit-track';
    const rotor = document.createElement('div');
    rotor.className = 'cf-orbit-rotor';
    const rotorFace = document.createElement('div');
    rotorFace.className = 'cf-orbit-rotor-face';
    rotorFace.setAttribute('data-layout-allow-overflow', 'true');
    const rotorCenter = document.createElement('div');
    rotorCenter.className = 'cf-orbit-center';
    if (settings.testLabel) {
      const effectLabel = document.createElement('span');
      effectLabel.className = 'cf-orbit-effect-label';
      if (settings.behindSubject) {
        effectLabel.setAttribute('data-layout-allow-occlusion', 'intentional orbit behind subject matte');
      }
      effectLabel.textContent = settings.testLabel;
      rotorCenter.appendChild(effectLabel);
    }
    const centerLabel = document.createElement('span');
    centerLabel.className = 'cf-orbit-center-label';
    if (settings.behindSubject) {
      centerLabel.setAttribute('data-layout-allow-occlusion', 'intentional orbit behind subject matte');
    }
    centerLabel.textContent = settings.centerLabel;
    rotorCenter.appendChild(centerLabel);
    rotor.append(rotorFace, rotorCenter);
    stage.append(track, rotor);

    const satellites = settings.items.map((item) => {
      const satellite = document.createElement('div');
      satellite.className = 'cf-orbit-satellite';
      satellite.style.setProperty('--cf-orbit-accent', item.accent || '#ffd970');
      const light = document.createElement('span');
      light.className = 'cf-orbit-light';
      light.setAttribute('aria-hidden', 'true');
      const text = document.createElement('span');
      text.className = 'cf-orbit-item-label';
      if (settings.behindSubject) {
        text.setAttribute('data-layout-allow-occlusion', 'intentional orbit behind subject matte');
      }
      text.textContent = item.label;
      satellite.append(light, text);
      stage.appendChild(satellite);
      const box = satellite.getBoundingClientRect();
      return { node: satellite, width: box.width, height: box.height };
    });

    if (!settings.behindSubject) {
      const caption = document.createElement('span');
      caption.className = 'cf-orbit-caption';
      caption.textContent = settings.caption;
      caption.style.bottom = `${settings.bottom}px`;
      mount.appendChild(caption);
    }

    const motionStart = settings.start + 0.22;
    const motionDuration = settings.duration - 0.44;
    const segmentCount = Math.max(18, Math.ceil(Math.abs(Number(settings.turns)) * 30));
    const segmentDuration = motionDuration / segmentCount;
    const angleOffset = Number(settings.startAngle);
    const phase = 360 / satellites.length;
    const atPoint = (angleDegrees, width, height) => {
      const radians = angleDegrees * Math.PI / 180;
      return {
        x: radius + radius * Math.cos(radians) - width / 2,
        y: radius + radius * Math.sin(radians) - height / 2,
      };
    };

    timeline.fromTo(mount,
      { opacity: 0 },
      { opacity: 1, duration: 0.08, ease: 'none' },
      settings.start);
    timeline.fromTo(stage,
      { scale: 0.94, opacity: 0 },
      { scale: 1, opacity: 1, duration: 0.34, ease: 'power3.out' },
      settings.start);
    timeline.fromTo(track,
      { opacity: 0 },
      { opacity: 0.85, duration: 0.28, ease: 'power2.out' },
      settings.start + 0.14);
    timeline.to(rotorFace,
      { rotation: 360 * Number(settings.rotorTurns), duration: motionDuration, ease: 'none' },
      motionStart);

    satellites.forEach(({ node, width, height }, itemIndex) => {
      const itemAngle = angleOffset + phase * itemIndex;
      const initial = atPoint(itemAngle, width, height);
      timeline.set(node,
        { x: initial.x, y: initial.y, opacity: 0, scale: 0.82 },
        settings.start);
      timeline.to(node,
        { opacity: 1, scale: 1, duration: 0.18, ease: 'back.out(1.55)' },
        settings.start + 0.06);
      for (let segment = 1; segment <= segmentCount; segment += 1) {
        const angle = itemAngle + 360 * Number(settings.turns) * segment / segmentCount;
        const point = atPoint(angle, width, height);
        timeline.to(node,
          { x: point.x, y: point.y, duration: segmentDuration, ease: 'none' },
          motionStart + segmentDuration * (segment - 1));
      }
      timeline.to(node,
        { opacity: 0, scale: 0.82, duration: 0.18, ease: 'power1.in' },
        settings.start + settings.duration - 0.18);
    });

    timeline.to(mount,
      { opacity: 0, duration: 0.02, ease: 'none' },
      settings.start + settings.duration - 0.02);
  }

  function addTimeLapseDawn(timeline, mount, options = {}) {
    const settings = {
      start: 0.2,
      duration: 4.1,
      clockTurns: 3,
      sunriseOpacity: 0.92,
      indicatorStagger: 0.24,
      caption: 'O TURNO SEGUE · OS INDICADORES ACENDEM EM SEQUÊNCIA',
      accent: '#d9a441',
      testLabel: null,
      ...options,
    };
    mount.replaceChildren();
    const board = document.createElement('section');
    board.className = 'cf-timeboard';
    board.style.setProperty('--cf-time-accent', settings.accent);

    const header = document.createElement('div');
    header.className = 'cf-timeboard-header';
    if (settings.testLabel) {
      const effectLabel = document.createElement('span');
      effectLabel.className = 'cf-timeboard-test-label';
      effectLabel.textContent = settings.testLabel;
      header.appendChild(effectLabel);
    }
    const profile = document.createElement('span');
    profile.className = 'cf-timeboard-profile';
    profile.textContent = 'NOITE → AMANHECER';
    header.appendChild(profile);

    const sky = document.createElement('div');
    sky.className = 'cf-timeboard-sky';
    const sunrise = document.createElement('div');
    sunrise.className = 'cf-timeboard-sunrise';
    const sun = document.createElement('div');
    sun.className = 'cf-timeboard-sun';
    sun.setAttribute('aria-hidden', 'true');
    const horizon = document.createElement('div');
    horizon.className = 'cf-timeboard-horizon';
    sky.append(sunrise, sun, horizon);

    const clock = document.createElement('div');
    clock.className = 'cf-timeboard-clock';
    clock.setAttribute('aria-label', 'Relógio analógico sem numerais');
    const hourHand = document.createElement('div');
    hourHand.className = 'cf-timeboard-hand cf-timeboard-hour-hand';
    hourHand.setAttribute('data-layout-ignore', 'true');
    const minuteHand = document.createElement('div');
    minuteHand.className = 'cf-timeboard-hand cf-timeboard-minute-hand';
    minuteHand.setAttribute('data-layout-ignore', 'true');
    clock.append(hourHand, minuteHand);

    const processLabel = document.createElement('div');
    processLabel.className = 'cf-timeboard-process-label';
    processLabel.textContent = 'FLUXO · SEM NUMERAIS';
    const valves = document.createElement('div');
    valves.className = 'cf-timeboard-valves';
    const line = document.createElement('span');
    line.className = 'cf-timeboard-valve-line';
    valves.appendChild(line);
    for (let index = 0; index < 4; index += 1) {
      const valve = document.createElement('span');
      valve.className = 'cf-timeboard-valve';
      valve.setAttribute('aria-label', `Etapa ${index + 1}`);
      valves.appendChild(valve);
    }

    const caption = document.createElement('div');
    caption.className = 'cf-timeboard-caption';
    caption.textContent = settings.caption;
    board.append(header, sky, clock, processLabel, valves, caption);

    const progress = document.createElement('div');
    progress.className = 'cf-timeboard-progress';
    const progressFill = document.createElement('span');
    progressFill.className = 'cf-timeboard-progress-fill';
    progress.appendChild(progressFill);
    mount.replaceChildren(board, progress);

    const duration = Number(settings.duration);
    const start = Number(settings.start);
    const motionDuration = duration * 0.56;
    const sunriseAt = start + duration * 0.16;
    const indicatorsAt = start + duration * 0.36;
    const captionAt = start + duration * 0.72;
    const exitAt = start + duration - 0.2;

    timeline.fromTo(mount,
      { autoAlpha: 0 },
      { autoAlpha: 1, duration: 0.08, ease: 'none' },
      start);
    timeline.fromTo(board,
      { y: 22, autoAlpha: 0 },
      { y: 0, autoAlpha: 1, duration: 0.34, ease: 'power2.out' },
      start);
    timeline.fromTo(sky,
      { autoAlpha: 0 },
      { autoAlpha: 1, duration: 0.25, ease: 'none' },
      start + 0.26);
    timeline.fromTo(sunrise,
      { opacity: 0 },
      { opacity: Number(settings.sunriseOpacity), duration: motionDuration, ease: 'sine.inOut' },
      sunriseAt);
    timeline.fromTo(sun,
      { y: 22, autoAlpha: 0 },
      { y: -98, autoAlpha: 1, duration: motionDuration, ease: 'sine.inOut' },
      sunriseAt);
    timeline.to(hourHand,
      { rotation: 360 * Number(settings.clockTurns), duration: motionDuration, ease: 'power2.inOut' },
      sunriseAt);
    timeline.to(minuteHand,
      { rotation: 720 * Number(settings.clockTurns), duration: motionDuration, ease: 'power2.inOut' },
      sunriseAt);
    [...valves.querySelectorAll('.cf-timeboard-valve')].forEach((valve, index) => {
      timeline.fromTo(valve,
        { autoAlpha: 0.3, scale: 0.9 },
        { autoAlpha: 1, scale: 1, duration: 0.16, ease: 'power2.out' },
        indicatorsAt + index * Number(settings.indicatorStagger));
    });
    timeline.fromTo(caption,
      { y: 12, autoAlpha: 0 },
      { y: 0, autoAlpha: 1, duration: 0.28, ease: 'power2.out' },
      captionAt);
    timeline.fromTo(progressFill,
      { scaleX: 0 },
      { scaleX: 1, duration, ease: 'none' },
      start + 0.1);
    timeline.to(mount,
      { autoAlpha: 0, duration: 0.16, ease: 'none' },
      exitAt);
    timeline.set(mount, { visibility: 'hidden' }, start + duration);
  }

  function addLetterByLetterTitle(timeline, mount, options = {}) {
    const settings = {
      start: 0.15,
      duration: 3,
      text: '',
      stagger: 0.055,
      revealAt: 2.55,
      accent: '#caff62',
      testLabel: null,
      ...options,
    };
    mount.replaceChildren();
    const card = document.createElement('section');
    card.className = 'cf-letter-title-card';
    card.style.setProperty('--cf-letter-accent', settings.accent);

    if (settings.testLabel) {
      const label = document.createElement('div');
      label.className = 'cf-letter-title-test-label';
      label.textContent = settings.testLabel;
      card.appendChild(label);
    }

    const title = document.createElement('div');
    title.className = 'cf-letter-title-text';
    title.setAttribute('aria-label', settings.text);
    if (!global.SplitText) throw new Error('letter-by-letter-title requires the local GSAP SplitText plugin');
    global.gsap.registerPlugin(global.SplitText);
    title.textContent = String(settings.text).trim().replace(/\s+/gu, ' ');
    const split = global.SplitText.create(title, {
      type: 'words,chars',
      wordsClass: 'cf-letter-title-word',
      charsClass: 'cf-letter-title-glyph',
      autoSplit: false,
    });
    const glyphs = split.chars;
    card.appendChild(title);

    const cue = document.createElement('div');
    cue.className = 'cf-letter-title-cue';
    cue.textContent = 'LEITURA → REVELAÇÃO';
    card.appendChild(cue);
    mount.replaceChildren(card);

    const start = Number(settings.start);
    const revealAt = start + Number(settings.revealAt);
    timeline.fromTo(mount,
      { opacity: 0 },
      { opacity: 1, duration: 0.08, ease: 'none' },
      start);
    timeline.fromTo(card,
      { y: 30, scale: 0.975, opacity: 0 },
      { y: 0, scale: 1, opacity: 1, duration: 0.34, ease: 'power3.out' },
      start + 0.08);
    timeline.fromTo(glyphs,
      { y: 84, opacity: 0, scale: 0.86 },
      { y: 0, opacity: 1, scale: 1, duration: 0.42, stagger: Number(settings.stagger), ease: 'back.out(1.3)' },
      start + 0.32);
    timeline.fromTo(cue,
      { y: 14, opacity: 0 },
      { y: 0, opacity: 1, duration: 0.24, ease: 'power2.out' },
      start + 0.68);
    timeline.to(mount,
      { opacity: 0, duration: 0.24, ease: 'sine.inOut' },
      revealAt - 0.24);
    timeline.set(mount, { visibility: 'hidden' }, revealAt);
  }

  function addTitleZoom(timeline, mount, options = {}) {
    const settings = {
      start: 2.22,
      duration: 2.28,
      text: '',
      peakScale: 1.24,
      settleScale: 1,
      accent: '#caff62',
      ease: 'power3.out',
      testLabel: null,
      ...options,
    };
    mount.replaceChildren();
    const wash = document.createElement('div');
    wash.className = 'cf-title-zoom-wash';
    const card = document.createElement('section');
    card.className = 'cf-title-zoom-card';
    card.style.setProperty('--cf-title-zoom-accent', settings.accent);

    if (settings.testLabel) {
      const label = document.createElement('div');
      label.className = 'cf-title-zoom-test-label';
      label.textContent = settings.testLabel;
      card.appendChild(label);
    }

    const title = document.createElement('div');
    title.className = 'cf-title-zoom-text';
    title.textContent = settings.text;
    title.setAttribute('aria-label', settings.text);
    const underline = document.createElement('div');
    underline.className = 'cf-title-zoom-underline';
    card.append(title, underline);
    mount.replaceChildren(wash, card);

    const start = Number(settings.start);
    const rise = 0.64;
    timeline.fromTo(mount,
      { opacity: 0 },
      { opacity: 1, duration: 0.06, ease: 'none' },
      start);
    timeline.fromTo(wash,
      { opacity: 0 },
      { opacity: 0.38, duration: 0.2, ease: 'power1.out' },
      start);
    timeline.fromTo(card,
      { scale: 0.42, y: 90, rotation: -4, opacity: 0, filter: 'blur(15px)' },
      { scale: Number(settings.peakScale), y: 0, rotation: 0, opacity: 1, filter: 'blur(0px)', duration: rise, ease: settings.ease },
      start);
    timeline.to(card,
      { scale: Number(settings.settleScale), duration: 0.38, ease: 'power3.inOut' },
      start + rise);
    timeline.fromTo(underline,
      { scaleX: 0 },
      { scaleX: 1, duration: 0.34, ease: 'power3.out' },
      start + 0.5);
    timeline.to(mount,
      { opacity: 0, duration: 0.16, ease: 'none' },
      start + Number(settings.duration) - 0.16);
    timeline.set(mount, { visibility: 'hidden' }, start + Number(settings.duration));
  }

  function addGsapTextPlugin(timeline, mount, options = {}) {
    const settings = {
      start: 0.2,
      duration: 2.2,
      fromText: 'ANTES',
      toText: 'DEPOIS',
      typeDuration: 1.5,
      mode: 'character',
      accent: '#caff62',
      testLabel: null,
      ...options,
    };
    if (!mount || !global.gsap || !global.TextPlugin) {
      throw new Error('gsap-text-plugin requires a mount, GSAP, and the local TextPlugin');
    }
    const start = Number(settings.start);
    const duration = Number(settings.duration);
    const typeDuration = Number(settings.typeDuration);
    if (![start, duration, typeDuration].every(Number.isFinite) || start < 0 || duration < 1.5 || typeDuration < 0.6 || typeDuration > duration - 0.55) {
      throw new Error('gsap-text-plugin timing is outside the supported range');
    }
    if (settings.mode !== 'character' && settings.mode !== 'word') {
      throw new Error('gsap-text-plugin mode must be character or word');
    }
    global.gsap.registerPlugin(global.TextPlugin);
    mount.replaceChildren();

    const panel = document.createElement('section');
    panel.className = 'cf-gsap-text-plugin-card';
    panel.style.setProperty('--cf-text-plugin-accent', String(settings.accent));
    const header = document.createElement('header');
    header.className = 'cf-gsap-text-plugin-header';
    const heading = document.createElement('strong');
    heading.className = 'cf-gsap-text-plugin-heading';
    heading.textContent = 'SUBSTITUIÇÃO DE TEXTO';
    header.appendChild(heading);
    if (settings.testLabel) {
      const label = document.createElement('span');
      label.className = 'cf-gsap-text-plugin-test-label';
      label.textContent = String(settings.testLabel);
      header.appendChild(label);
    }
    panel.appendChild(header);

    const value = document.createElement('div');
    value.className = 'cf-gsap-text-plugin-value';
    value.setAttribute('aria-label', String(settings.toText));
    value.textContent = String(settings.fromText);
    panel.appendChild(value);

    const cue = document.createElement('div');
    cue.className = 'cf-gsap-text-plugin-cue';
    cue.textContent = settings.mode === 'word' ? 'PALAVRA POR PALAVRA' : 'CARACTERE POR CARACTERE';
    panel.appendChild(cue);
    mount.appendChild(panel);

    timeline.fromTo(mount,
      { autoAlpha: 0 },
      { autoAlpha: 1, duration: 0.08, ease: 'none' },
      start);
    timeline.fromTo(panel,
      { y: 28, scale: 0.975, opacity: 0 },
      { y: 0, scale: 1, opacity: 1, duration: 0.32, ease: 'power3.out' },
      start + 0.08);
    timeline.to(value, {
      text: {
        value: String(settings.toText),
        delimiter: settings.mode === 'word' ? ' ' : '',
      },
      duration: typeDuration,
      ease: 'none',
    }, start + 0.36);
    const exitDuration = Math.min(0.24, duration * 0.12);
    const end = start + duration;
    timeline.to(mount,
      { autoAlpha: 0, duration: exitDuration, ease: 'sine.inOut' },
      end - exitDuration);
    timeline.set(mount, { visibility: 'hidden' }, end);
  }

  function addVideoInsetMorph(timeline, stage, root, options = {}) {
    const settings = {
      start: 2.02,
      duration: 2.3,
      title: '',
      scale: 0.70,
      xPercent: 13.4,
      yPercent: -6.8,
      accent: '#caff62',
      testLabel: null,
      ...options,
    };
    const width = root.clientWidth;
    const height = root.clientHeight;
    root.classList.add('cf-video-inset-active');
    const dx = width * Number(settings.xPercent) / 100;
    const dy = height * Number(settings.yPercent) / 100;
    const leftClearance = width * (1 - Number(settings.scale)) / 2 + dx;
    const panel = document.createElement('section');
    panel.className = 'cf-video-inset-panel';
    panel.style.setProperty('--cf-video-inset-accent', settings.accent);
    panel.style.setProperty('--cf-video-inset-copy-width', `${Math.max(140, leftClearance - 84)}px`);
    panel.setAttribute('aria-label', 'Chamada lateral do vídeo');
    panel.setAttribute('data-layout-allow-occlusion', 'intentional transformed-video layer');

    const copy = document.createElement('div');
    copy.className = 'cf-video-inset-copy';
    if (settings.testLabel) {
      const label = document.createElement('div');
      label.className = 'cf-video-inset-test-label';
      label.id = 'video-inset-test-label';
      label.textContent = settings.testLabel;
      label.setAttribute('data-layout-allow-occlusion', 'intentional transformed-video layer');
      copy.appendChild(label);
    }
    const title = document.createElement('div');
    title.className = 'cf-video-inset-title';
    title.textContent = settings.title;
    title.setAttribute('aria-label', settings.title);
    title.setAttribute('data-layout-allow-occlusion', 'intentional transformed-video layer');
    const underline = document.createElement('div');
    underline.className = 'cf-video-inset-underline';
    copy.append(title, underline);
    panel.appendChild(copy);
    root.insertBefore(panel, stage);
    stage.style.setProperty('--cf-video-inset-accent', settings.accent);

    const start = Number(settings.start);
    const morphDuration = Math.min(0.82, Number(settings.duration));
    timeline.fromTo(panel,
      { opacity: 0 },
      { opacity: 1, duration: 0.3, ease: 'power2.out' },
      start);
    timeline.fromTo(stage,
      { x: 0, y: 0, scale: 1, borderWidth: 0, borderRadius: 0 },
      { x: dx, y: dy, scale: Number(settings.scale), borderWidth: 6, borderRadius: 28,
        boxShadow: '0 24px 70px rgba(0,0,0,.52)', duration: morphDuration, ease: 'power3.inOut' },
      start);
    timeline.fromTo(underline,
      { scaleX: 0 },
      { scaleX: 1, duration: 0.42, ease: 'power3.out' },
      start + 0.48);
    if (settings.testLabel) {
      timeline.to('#video-inset-test-label', { opacity: 0, duration: 0.16, ease: 'none' },
        start + Number(settings.duration) - 0.16);
    }
  }

  function addProofWindowLayout(timeline, stage, root, options = {}) {
    const settings = {
      start: 0.16,
      duration: 4.2,
      proofImage: 'proof-still.jpg',
      referenceLabel: 'QUADRO FIXO · +0,75 S',
      splitY: 0.40,
      accent: '#caff62',
      testLabel: null,
      ...options,
    };
    const width = root.clientWidth;
    const height = root.clientHeight;
    const splitY = Number(settings.splitY);
    const stageScale = 1 - splitY;
    const stageY = height * splitY / 2;
    root.classList.add('cf-proof-window-active');

    const panel = document.createElement('section');
    panel.className = 'cf-proof-window-panel';
    panel.style.height = `${splitY * 100}%`;
    panel.style.setProperty('--cf-proof-accent', settings.accent);
    panel.setAttribute('aria-label', 'Imagem de prova acima do vídeo do apresentador');

    const card = document.createElement('div');
    card.className = 'cf-proof-window-card';
    card.style.width = `${Math.min(428, width * 0.78)}px`;
    card.style.marginLeft = `${-Math.min(428, width * 0.78) / 2}px`;
    const image = document.createElement('img');
    image.className = 'cf-proof-window-image';
    image.src = `assets/${settings.proofImage}`;
    image.alt = 'Quadro de referência extraído do próprio vídeo';
    card.appendChild(image);
    panel.appendChild(card);

    const reference = document.createElement('div');
    reference.className = 'cf-proof-window-reference';
    reference.textContent = settings.referenceLabel;
    reference.setAttribute('data-layout-allow-occlusion', 'intentional proof-window reveal');
    panel.appendChild(reference);

    if (settings.testLabel) {
      const label = document.createElement('div');
      label.id = 'proof-window-test-label';
      label.className = 'cf-proof-window-test-label';
      label.textContent = settings.testLabel;
      label.setAttribute('data-layout-allow-occlusion', 'intentional proof-window reveal');
      panel.appendChild(label);
    }

    root.insertBefore(panel, stage);
    timeline.fromTo(panel,
      { opacity: 0, y: -18 },
      { opacity: 1, y: 0, duration: 0.36, ease: 'power2.out' },
      Number(settings.start));
    timeline.fromTo(card,
      { opacity: 0, y: 28, scale: 0.96 },
      { opacity: 1, y: 0, scale: 1, duration: 0.46, ease: 'back.out(1.12)' },
      Number(settings.start) + 0.08);
    timeline.fromTo(stage,
      { x: 0, y: 0, scale: 1, borderRadius: 0 },
      { x: 0, y: stageY, scale: stageScale, borderRadius: 16,
        duration: 0.58, ease: 'power3.inOut' },
      Number(settings.start));
    if (settings.testLabel) {
      timeline.to('#proof-window-test-label',
        { opacity: 0, duration: 0.16, ease: 'none' },
        Number(settings.start) + Number(settings.duration) - 0.18);
    }
  }

  function addProofFullscreenLayout(timeline, root, options = {}) {
    const settings = {
      start: 1.25,
      duration: 2.6,
      proofImage: 'proof-still.jpg',
      referenceLabel: 'QUADRO FIXO · +0,50 S',
      accent: '#caff62',
      transition: 'power3.inOut',
      testLabel: null,
      ...options,
    };
    const panel = document.createElement('section');
    panel.className = 'cf-proof-fullscreen-panel';
    panel.style.setProperty('--cf-proof-fullscreen-accent', settings.accent);
    panel.setAttribute('aria-label', 'Quadro de prova em tela cheia');
    panel.setAttribute('data-layout-allow-occlusion', 'intentional full-screen proof overlay');

    const image = document.createElement('img');
    image.className = 'cf-proof-fullscreen-image';
    image.src = `assets/${settings.proofImage}`;
    image.alt = 'Quadro fixo extraído do próprio vídeo';
    panel.appendChild(image);

    const frame = document.createElement('div');
    frame.className = 'cf-proof-fullscreen-frame';
    frame.setAttribute('aria-hidden', 'true');
    panel.appendChild(frame);

    if (settings.testLabel) {
      const label = document.createElement('div');
      label.id = 'proof-fullscreen-test-label';
      label.className = 'cf-proof-fullscreen-test-label';
      label.textContent = settings.testLabel;
      label.setAttribute('data-layout-allow-occlusion', 'intentional full-screen proof overlay');
      panel.appendChild(label);
    }

    const reference = document.createElement('div');
    reference.className = 'cf-proof-fullscreen-reference';
    reference.textContent = settings.referenceLabel;
    reference.setAttribute('data-layout-allow-occlusion', 'intentional full-screen proof overlay');
    panel.appendChild(reference);
    root.appendChild(panel);

    const start = Number(settings.start);
    const duration = Number(settings.duration);
    const exitDuration = Math.min(0.32, duration * 0.24);
    timeline.fromTo(panel,
      { scale: 0.74, autoAlpha: 0, borderRadius: 28 },
      { scale: 1, autoAlpha: 1, borderRadius: 0, duration: 0.58, ease: settings.transition },
      start);
    timeline.to(panel,
      { autoAlpha: 0, duration: exitDuration, ease: 'power2.in' },
      start + duration - exitDuration);
  }

  function addMotionPath(timeline, mount, options = {}) {
    const settings = {
      start: 0.2,
      duration: 4,
      viewBox: '0 0 1080 1920',
      path: 'M 120 1180 C 320 710 690 1230 960 560',
      stroke: '#61E9FF',
      accent: '#CAFF62',
      markerRadius: 30,
      autoRotate: true,
      testLabel: null,
      ...options,
    };
    if (!mount || !global.gsap || !global.MotionPathPlugin) {
      throw new Error('motion-path requires a mount, GSAP, and local MotionPathPlugin');
    }
    const start = Number(settings.start);
    const duration = Number(settings.duration);
    if (!Number.isFinite(start) || start < 0 || !Number.isFinite(duration) || duration < 2.4) {
      throw new Error('motion-path timing is outside the supported range');
    }
    if (typeof settings.path !== 'string' || settings.path.length > 6000 || !/[Mm]/.test(settings.path) || !/^[MmLlHhVvCcSsQqTtAaZz0-9eE+.,\-\s]+$/.test(settings.path)) {
      throw new Error('motion-path needs a safe SVG path');
    }
    const box = String(settings.viewBox).trim().split(/[\s,]+/).map(Number);
    if (box.length !== 4 || !box.every(Number.isFinite) || box[2] <= 0 || box[3] <= 0) {
      throw new Error('motion-path viewBox is invalid');
    }
    global.gsap.registerPlugin(global.MotionPathPlugin);
    mount.replaceChildren();
    const svgNamespace = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(svgNamespace, 'svg');
    svg.setAttribute('viewBox', settings.viewBox);
    svg.setAttribute('preserveAspectRatio', 'none');
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', 'Objeto seguindo uma trajetória SVG com MotionPathPlugin');

    const route = document.createElementNS(svgNamespace, 'path');
    route.setAttribute('d', settings.path);
    route.setAttribute('fill', 'none');
    route.setAttribute('stroke', settings.stroke);
    route.setAttribute('stroke-width', '10');
    route.setAttribute('stroke-linecap', 'round');
    route.setAttribute('stroke-linejoin', 'round');
    route.setAttribute('opacity', '0.84');
    route.classList.add('cf-motion-path-route');
    svg.appendChild(route);

    const marker = document.createElementNS(svgNamespace, 'g');
    marker.classList.add('cf-motion-path-marker');
    marker.setAttribute('aria-hidden', 'true');
    marker.setAttribute('data-layout-allow-orbit', '');
    marker.setAttribute('data-layout-allow-overflow', 'intentional marker following the path tangent');
    const radius = Number(settings.markerRadius);
    if (!Number.isFinite(radius) || radius < 10 || radius > 70) throw new Error('motion-path markerRadius is outside the supported range');
    const halo = document.createElementNS(svgNamespace, 'circle');
    halo.setAttribute('r', String(radius + 8));
    halo.setAttribute('fill', settings.accent);
    halo.setAttribute('opacity', '0.2');
    const dot = document.createElementNS(svgNamespace, 'circle');
    dot.setAttribute('r', String(radius));
    dot.setAttribute('fill', '#101719');
    dot.setAttribute('stroke', settings.accent);
    dot.setAttribute('stroke-width', '7');
    const arrow = document.createElementNS(svgNamespace, 'path');
    arrow.setAttribute('d', `M ${-radius * 0.55} ${-radius * 0.45} L ${radius * 0.62} 0 L ${-radius * 0.55} ${radius * 0.45} Z`);
    arrow.setAttribute('fill', settings.accent);
    marker.append(halo, dot, arrow);
    svg.appendChild(marker);
    mount.appendChild(svg);

    if (settings.testLabel) {
      const label = document.createElement('div');
      label.className = 'cf-motion-path-test-label';
      label.textContent = String(settings.testLabel);
      mount.appendChild(label);
    }

    const travelDuration = duration - 0.52;
    timeline.set(mount, { autoAlpha: 0, visibility: 'hidden' }, start);
    timeline.to(mount, { autoAlpha: 1, duration: 0.2, ease: 'power2.out' }, start);
    timeline.set(marker, { autoAlpha: 0, scale: 0.65, transformOrigin: '50% 50%' }, start + 0.12);
    timeline.to(marker, { autoAlpha: 1, scale: 1, duration: 0.2, ease: 'back.out(1.6)' }, start + 0.12);
    timeline.to(marker, {
      motionPath: {
        path: route,
        align: route,
        alignOrigin: [0.5, 0.5],
        autoRotate: settings.autoRotate === true,
      },
      duration: travelDuration,
      ease: 'none',
    }, start + 0.32);
    timeline.to(mount, { autoAlpha: 0, duration: 0.2, ease: 'power1.out' }, start + duration - 0.2);
  }

  function addGsapEasePack(timeline, mount, options = {}) {
    const settings = {
      start: 0.2,
      duration: 4,
      customEasePath: 'M0,0 C0.22,0.74 0.22,1 1,1',
      bounceStrength: 0.68,
      wiggles: 6,
      wiggleDistance: 68,
      roughPoints: 12,
      instanceKey: 'default',
      testLabel: null,
      ...options,
    };
    const required = [global.CustomEase, global.CustomBounce, global.CustomWiggle, global.RoughEase];
    if (!mount || !global.gsap || required.some((plugin) => !plugin)) {
      throw new Error('gsap-ease-pack requires GSAP, CustomEase, CustomBounce, CustomWiggle, and EasePack/RoughEase');
    }
    const start = Number(settings.start);
    const duration = Number(settings.duration);
    const bounceStrength = Number(settings.bounceStrength);
    const wiggles = Number(settings.wiggles);
    const wiggleDistance = Number(settings.wiggleDistance);
    const roughPoints = Number(settings.roughPoints);
    if (!Number.isFinite(start) || start < 0 || !Number.isFinite(duration) || duration < 3.2) {
      throw new Error('gsap-ease-pack timing is outside the supported range');
    }
    if (!Number.isFinite(bounceStrength) || bounceStrength < 0.2 || bounceStrength > 0.9
      || !Number.isInteger(wiggles) || wiggles < 2 || wiggles > 12
      || !Number.isFinite(wiggleDistance) || wiggleDistance < 20 || wiggleDistance > 180
      || !Number.isInteger(roughPoints) || roughPoints < 6 || roughPoints > 40) {
      throw new Error('gsap-ease-pack parameters are outside the supported range');
    }
    if (typeof settings.customEasePath !== 'string' || settings.customEasePath.length > 256
      || !/^M0(?:\.0+)?,0(?:\.0+)?\s+C[\d\s.,-]+1,1$/i.test(settings.customEasePath)) {
      throw new Error('gsap-ease-pack customEasePath must be a normalized SVG ease path from 0,0 to 1,1');
    }

    global.gsap.registerPlugin(global.CustomEase, global.CustomBounce, global.CustomWiggle);
    const key = String(settings.instanceKey).replace(/[^A-Za-z0-9_-]/g, '_');
    const customEaseId = `cfCustomEase_${key}`;
    const bounceEaseId = `cfCustomBounce_${key}`;
    const wiggleEaseId = `cfCustomWiggle_${key}`;
    global.CustomEase.create(customEaseId, settings.customEasePath);
    global.CustomBounce.create(bounceEaseId, { strength: bounceStrength, squash: 1.1 });
    global.CustomWiggle.create(wiggleEaseId, { wiggles, type: 'easeInOut' });
    const roughEase = global.RoughEase.config({
      points: roughPoints,
      randomize: false,
      clamp: true,
      taper: 'out',
      template: 'power1.out',
      strength: 0.7,
    });

    mount.replaceChildren();
    const panel = document.createElement('section');
    panel.className = 'cf-gsap-eases-panel';
    panel.setAttribute('aria-label', 'Curvas de easing GSAP em execução');
    const header = document.createElement('header');
    header.className = 'cf-gsap-eases-header';
    const heading = document.createElement('strong');
    heading.textContent = 'M05 · GSAP EASES';
    header.appendChild(heading);
    if (settings.testLabel) {
      const label = document.createElement('span');
      label.className = 'cf-gsap-eases-test-label';
      label.textContent = String(settings.testLabel);
      header.appendChild(label);
    }
    panel.appendChild(header);

    const laneDefinitions = [
      { name: 'CUSTOM EASE', kind: 'custom' },
      { name: 'CUSTOM BOUNCE', kind: 'bounce' },
      { name: 'CUSTOM WIGGLE', kind: 'wiggle' },
      { name: 'EASEPACK · ROUGH', kind: 'rough' },
    ];
    const laneElements = {};
    for (const definition of laneDefinitions) {
      const lane = document.createElement('div');
      lane.className = 'cf-gsap-ease-lane';
      const label = document.createElement('span');
      label.className = 'cf-gsap-ease-name';
      label.textContent = definition.name;
      const track = document.createElement('div');
      track.className = `cf-gsap-ease-track cf-gsap-ease-track-${definition.kind}`;
      const dot = document.createElement('span');
      dot.className = `cf-gsap-ease-dot cf-gsap-ease-dot-${definition.kind}`;
      dot.setAttribute('aria-hidden', 'true');
      if (definition.kind === 'bounce') {
        dot.setAttribute('data-layout-allow-overflow', 'intentional bounce arc above the track');
      }
      track.appendChild(dot);
      lane.append(label, track);
      panel.appendChild(lane);
      laneElements[definition.kind] = { track, dot };
    }
    mount.appendChild(panel);

    const travelFor = (kind) => Math.max(80, laneElements[kind].track.clientWidth - 72);
    if (Object.values(laneElements).some(({ track }) => track.clientWidth < 110)) {
      throw new Error('gsap-ease-pack layout did not produce a measurable track');
    }
    const motionDuration = duration - 0.46;
    timeline.set(mount, { autoAlpha: 0, visibility: 'hidden' }, start);
    timeline.fromTo(mount, { autoAlpha: 0, y: 18 }, {
      autoAlpha: 1, y: 0, duration: 0.18, ease: 'power2.out',
    }, start);
    for (const [kind, { dot }] of Object.entries(laneElements)) {
      timeline.set(dot, { autoAlpha: 0, x: kind === 'wiggle' ? 60 : 0, y: 0, scaleX: 1, scaleY: 1 }, start + 0.18);
      timeline.to(dot, { autoAlpha: 1, duration: 0.08, ease: 'none' }, start + 0.18);
    }
    timeline.to(laneElements.custom.dot, {
      x: travelFor('custom'), duration: motionDuration, ease: customEaseId,
    }, start + 0.18);
    timeline.set(laneElements.bounce.dot, { y: -40, transformOrigin: '50% 100%' }, start + 0.18);
    timeline.to(laneElements.bounce.dot, {
      y: 0, duration: motionDuration, ease: bounceEaseId,
      transformOrigin: '50% 100%',
    }, start + 0.18);
    timeline.to(laneElements.bounce.dot, {
      scaleX: 1.3, scaleY: 0.72, duration: motionDuration, ease: `${bounceEaseId}-squash`,
      transformOrigin: '50% 100%',
    }, start + 0.18);
    timeline.to(laneElements.wiggle.dot, {
      x: 60 + Math.min(wiggleDistance, travelFor('wiggle') * 0.45),
      duration: motionDuration, ease: wiggleEaseId,
    }, start + 0.18);
    timeline.to(laneElements.rough.dot, {
      x: travelFor('rough'), duration: motionDuration, ease: roughEase,
    }, start + 0.18);
    timeline.to(mount, { autoAlpha: 0, duration: 0.18, ease: 'power2.in' }, start + duration - 0.18);
  }

  function addGsapPhysics2D(timeline, mount, options = {}) {
    const settings = {
      start: 0.2,
      duration: 4,
      velocity: 430,
      angle: -55,
      gravity: 306,
      propertyVelocity: 100,
      propertyAcceleration: 20,
      propertyFriction: 0,
      propertyScaleMax: 420,
      propertyLabel: 'VALOR FÍSICO',
      instanceKey: 'default',
      testLabel: null,
      ...options,
    };
    const required = [global.Physics2DPlugin, global.PhysicsPropsPlugin];
    if (!mount || !global.gsap || required.some((plugin) => !plugin)) {
      throw new Error('gsap-physics-2d requires GSAP, Physics2DPlugin, and PhysicsPropsPlugin');
    }
    const start = Number(settings.start);
    const duration = Number(settings.duration);
    const velocity = Number(settings.velocity);
    const angle = Number(settings.angle);
    const gravity = Number(settings.gravity);
    const propertyVelocity = Number(settings.propertyVelocity);
    const propertyAcceleration = Number(settings.propertyAcceleration);
    const propertyFriction = Number(settings.propertyFriction);
    const propertyScaleMax = Number(settings.propertyScaleMax);
    if (!Number.isFinite(start) || start < 0 || !Number.isFinite(duration) || duration < 3.2) {
      throw new Error('gsap-physics-2d timing is outside the supported range');
    }
    if (!Number.isFinite(velocity) || velocity < 180 || velocity > 1000
      || !Number.isFinite(angle) || angle < -80 || angle > -25
      || !Number.isFinite(gravity) || gravity < 180 || gravity > 1200
      || !Number.isFinite(propertyVelocity) || propertyVelocity < 20 || propertyVelocity > 300
      || !Number.isFinite(propertyAcceleration) || propertyAcceleration < -40 || propertyAcceleration > 80
      || !Number.isFinite(propertyFriction) || propertyFriction < 0 || propertyFriction > 1
      || !Number.isFinite(propertyScaleMax) || propertyScaleMax < 100 || propertyScaleMax > 1000) {
      throw new Error('gsap-physics-2d parameters are outside the supported range');
    }
    if (typeof settings.propertyLabel !== 'string' || !settings.propertyLabel.trim() || settings.propertyLabel.length > 24) {
      throw new Error('gsap-physics-2d propertyLabel must have 1–24 characters');
    }

    global.gsap.registerPlugin(global.Physics2DPlugin, global.PhysicsPropsPlugin);
    mount.replaceChildren();
    const panel = document.createElement('section');
    panel.className = 'cf-gsap-physics-panel';
    panel.setAttribute('aria-label', 'GSAP Physics2D e PhysicsProps em execução');

    const header = document.createElement('header');
    header.className = 'cf-gsap-physics-header';
    const heading = document.createElement('strong');
    heading.textContent = 'M07 · PHYSICS 2D + PROPS';
    header.appendChild(heading);
    if (settings.testLabel) {
      const label = document.createElement('span');
      label.className = 'cf-gsap-physics-test-label';
      label.textContent = String(settings.testLabel);
      header.appendChild(label);
    }

    const ballisticLane = document.createElement('div');
    ballisticLane.className = 'cf-gsap-physics-lane cf-gsap-physics-lane-ballistic';
    const ballisticLabel = document.createElement('span');
    ballisticLabel.className = 'cf-gsap-physics-name';
    ballisticLabel.textContent = 'PHYSICS2D · ARCO';
    const track = document.createElement('div');
    track.className = 'cf-gsap-physics-track';
    const baseline = document.createElement('span');
    baseline.className = 'cf-gsap-physics-baseline';
    baseline.setAttribute('aria-hidden', 'true');
    const projectile = document.createElement('span');
    projectile.className = 'cf-gsap-physics-projectile';
    projectile.setAttribute('aria-hidden', 'true');
    const startMark = document.createElement('span');
    startMark.className = 'cf-gsap-physics-start';
    startMark.textContent = 'LANÇAMENTO';
    const endMark = document.createElement('span');
    endMark.className = 'cf-gsap-physics-end';
    endMark.textContent = 'GRAVIDADE';
    track.append(baseline, startMark, endMark, projectile);
    ballisticLane.append(ballisticLabel, track);

    const propsLane = document.createElement('div');
    propsLane.className = 'cf-gsap-physics-lane cf-gsap-physics-lane-props';
    const propsLabel = document.createElement('span');
    propsLabel.className = 'cf-gsap-physics-name';
    propsLabel.textContent = 'PHYSICSPROPS · ' + String(settings.propertyLabel).toUpperCase();
    const metric = document.createElement('div');
    metric.className = 'cf-gsap-physics-metric';
    const readout = document.createElement('strong');
    readout.className = 'cf-gsap-physics-readout';
    readout.textContent = '0 u';
    const bar = document.createElement('span');
    bar.className = 'cf-gsap-physics-bar';
    const fill = document.createElement('span');
    fill.className = 'cf-gsap-physics-fill';
    fill.style.transform = 'scaleX(0)';
    bar.appendChild(fill);
    metric.append(readout, bar);
    propsLane.append(propsLabel, metric);
    panel.append(header, ballisticLane, propsLane);
    mount.appendChild(panel);

    const motionDuration = Math.min(2.3, duration - 0.8);
    const motionStart = start + 0.42;
    const propertyState = { value: 0 };
    timeline.set(mount, { autoAlpha: 0, visibility: 'hidden' }, start);
    timeline.fromTo(mount, { autoAlpha: 0, y: 18 }, {
      autoAlpha: 1, y: 0, duration: 0.18, ease: 'power2.out',
    }, start);
    timeline.set(projectile, { x: 0, y: 0, autoAlpha: 1 }, motionStart);
    timeline.to(projectile, {
      duration: motionDuration,
      physics2D: { velocity, angle, gravity },
    }, motionStart);
    timeline.to(propertyState, {
      duration: motionDuration,
      physicsProps: { value: { velocity: propertyVelocity, acceleration: propertyAcceleration, friction: propertyFriction } },
      onUpdate() {
        const value = Number(propertyState.value);
        const normalized = Math.max(0, Math.min(1, value / propertyScaleMax));
        fill.style.transform = `scaleX(${normalized})`;
        readout.textContent = `${Math.round(value)} u`;
      },
    }, motionStart);
    timeline.to(mount, { autoAlpha: 0, duration: 0.18, ease: 'power2.in' }, start + duration - 0.18);
    timeline.set(mount, { visibility: 'hidden' }, start + duration);
  }

  function addDeterministicScrambleText(timeline, mount, options = {}) {
    const settings = {
      start: 0.2,
      duration: 3.8,
      text: 'FLUXO INTEGRADO',
      chars: 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789#%&*<>/',
      seed: 20261204,
      fps: 15,
      settleHold: 0.5,
      instanceKey: 'default',
      testLabel: null,
      ...options,
    };
    if (!mount || !timeline || !global.gsap) {
      throw new Error('deterministic-scramble-text requires a mount and GSAP timeline');
    }
    const start = Number(settings.start);
    const duration = Number(settings.duration);
    const fps = Number(settings.fps);
    const seed = Number(settings.seed);
    const settleHold = Number(settings.settleHold);
    const revealDuration = duration - settleHold;
    const text = settings.text;
    const chars = typeof settings.chars === 'string' ? Array.from(settings.chars) : [];
    if (!Number.isFinite(start) || start < 0 || !Number.isFinite(duration) || duration < 0.25
      || !Number.isFinite(fps) || fps < 5 || fps > 30
      || !Number.isFinite(settleHold) || settleHold < 0 || settleHold > 2
      || revealDuration < 0.25
      || !Number.isInteger(seed) || seed < 0 || seed > 0xFFFFFFFF) {
      throw new Error('deterministic-scramble-text timing, settleHold, fps, or seed is outside the supported range');
    }
    if (typeof text !== 'string' || !text.trim() || Array.from(text).length > 40
      || Array.from(text).some((char) => char.charCodeAt(0) < 32)) {
      throw new Error('deterministic-scramble-text text must have 1–40 printable characters');
    }
    if (chars.length < 4 || chars.length > 64
      || chars.some((char) => char.charCodeAt(0) < 33 || char.charCodeAt(0) > 126)
      || new Set(chars).size !== chars.length) {
      throw new Error('deterministic-scramble-text chars must contain 4–64 unique printable ASCII symbols');
    }

    let randomSeed = seed >>> 0;
    const random = () => {
      randomSeed = (randomSeed * 1664525 + 1013904223) % 4294967296;
      return randomSeed / 4294967296;
    };
    const target = Array.from(text);
    const frameCount = Math.max(2, Math.round(revealDuration * fps));
    const frames = [];
    for (let frameIndex = 0; frameIndex <= frameCount; frameIndex += 1) {
      const revealed = Math.floor((target.length * frameIndex) / frameCount);
      let frame = target.slice(0, revealed).join('');
      for (let charIndex = revealed; charIndex < target.length; charIndex += 1) {
        const targetChar = target[charIndex];
        frame += /\s/.test(targetChar) ? targetChar : chars[Math.floor(random() * chars.length)];
      }
      frames.push(frame);
    }
    frames[frameCount] = text;

    mount.replaceChildren();
    const panel = document.createElement('section');
    panel.className = 'cf-deterministic-scramble-panel';
    panel.setAttribute('aria-label', 'Texto embaralhado determinístico Heditor');
    const header = document.createElement('header');
    header.className = 'cf-deterministic-scramble-header';
    const heading = document.createElement('strong');
    heading.textContent = 'M08 · SCRAMBLE';
    header.appendChild(heading);
    if (settings.testLabel) {
      const label = document.createElement('span');
      label.className = 'cf-deterministic-scramble-test-label';
      label.textContent = String(settings.testLabel);
      header.appendChild(label);
    }

    const method = document.createElement('p');
    method.className = 'cf-deterministic-scramble-method';
    method.textContent = `HEDITOR BASE_JS · SEED ${seed} · ${fps} FPS`;
    const output = document.createElement('strong');
    output.className = 'cf-deterministic-scramble-output';
    output.setAttribute('aria-live', 'off');
    output.textContent = frames[0];
    const footer = document.createElement('div');
    footer.className = 'cf-deterministic-scramble-footer';
    const readout = document.createElement('strong');
    readout.className = 'cf-deterministic-scramble-frame';
    readout.textContent = `FRAME 1 / ${frameCount + 1}`;
    const bar = document.createElement('span');
    bar.className = 'cf-deterministic-scramble-bar';
    const fill = document.createElement('span');
    fill.className = 'cf-deterministic-scramble-fill';
    fill.style.transform = 'scaleX(0)';
    bar.appendChild(fill);
    footer.append(readout, bar);
    panel.append(header, method, output, footer);
    mount.appendChild(panel);

    const state = { progress: 0 };
    timeline.set(mount, { autoAlpha: 0, y: 16, visibility: 'hidden' }, start);
    timeline.fromTo(mount, { autoAlpha: 0, y: 16 }, {
      autoAlpha: 1, y: 0, duration: 0.16, ease: 'power2.out',
    }, start);
    timeline.fromTo(state, { progress: 0 }, {
      progress: 1,
      duration: revealDuration,
      ease: 'none',
      immediateRender: false,
      onUpdate() {
        const frameIndex = Math.min(frameCount, Math.floor(state.progress * frameCount + 1e-6));
        output.textContent = frames[frameIndex];
        readout.textContent = `FRAME ${frameIndex + 1} / ${frameCount + 1}`;
        fill.style.transform = `scaleX(${frameIndex / frameCount})`;
      },
    }, start + 0.2);
    timeline.to(mount, { autoAlpha: 0, duration: 0.16, ease: 'power2.in' }, start + duration + 0.2);
    timeline.set(mount, { visibility: 'hidden' }, start + duration + 0.36);
  }

  function addSvgMotion(timeline, root, options = {}) {
    const settings = {
      start: 0.25,
      duration: 3.8,
      viewBox: '0 0 900 420',
      path: 'M 100 280 C 225 280 292 150 450 150 S 675 280 800 280',
      stroke: '#61E9FF',
      accent: '#CAFF62',
      strokeWidth: 15,
      drawDuration: 1.8,
      nodes: [
        { x: 100, y: 280, label: 'PROMPT', labelSide: 'below' },
        { x: 450, y: 150, label: 'PROCESSO', labelSide: 'above' },
        { x: 800, y: 280, label: 'RESULTADO', labelSide: 'below' },
      ],
      testLabel: null,
      ...options,
    };
    if (!root || !global.gsap || !global.DrawSVGPlugin) throw new Error('svg-motion requires a root, GSAP, and the local DrawSVGPlugin');
    global.gsap.registerPlugin(global.DrawSVGPlugin);
    const start = Number(settings.start);
    const duration = Number(settings.duration);
    const drawDuration = Number(settings.drawDuration);
    if (![start, duration, drawDuration].every(Number.isFinite) || start < 0 || duration < 2.5 || drawDuration < 0.6 || drawDuration > duration - 0.55) {
      throw new Error('svg-motion timing is outside the supported range');
    }
    if (!Array.isArray(settings.nodes) || settings.nodes.length < 2 || settings.nodes.length > 4) {
      throw new Error('svg-motion requires two to four nodes');
    }

    const svgNamespace = 'http://www.w3.org/2000/svg';
    const panel = document.createElement('section');
    panel.className = 'cf-svg-motion-panel';
    panel.setAttribute('aria-label', 'Demonstração de desenho progressivo SVG');
    panel.setAttribute('data-layout-allow-occlusion', 'intentional SVG effect panel');

    const header = document.createElement('div');
    header.className = 'cf-svg-motion-header';
    const heading = document.createElement('div');
    heading.className = 'cf-svg-motion-heading';
    heading.textContent = 'ROTA DE EDIÇÃO';
    header.appendChild(heading);
    if (settings.testLabel) {
      const testLabel = document.createElement('div');
      testLabel.id = 'svg-motion-test-label';
      testLabel.className = 'cf-svg-motion-test-label';
      testLabel.textContent = settings.testLabel;
      header.appendChild(testLabel);
    }
    panel.appendChild(header);

    const svg = document.createElementNS(svgNamespace, 'svg');
    svg.setAttribute('viewBox', String(settings.viewBox));
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', 'Caminho vetorial revelado por traçado');
    svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');

    const glow = document.createElementNS(svgNamespace, 'path');
    glow.setAttribute('d', String(settings.path));
    glow.setAttribute('fill', 'none');
    glow.setAttribute('stroke', String(settings.accent));
    glow.setAttribute('stroke-width', String(Number(settings.strokeWidth) * 2.7));
    glow.setAttribute('stroke-linecap', 'butt');
    glow.setAttribute('stroke-linejoin', 'round');
    glow.style.opacity = '0.2';
    glow.classList.add('cf-svg-motion-glow');
    svg.appendChild(glow);

    const line = document.createElementNS(svgNamespace, 'path');
    line.setAttribute('d', String(settings.path));
    line.setAttribute('fill', 'none');
    line.setAttribute('stroke', String(settings.stroke));
    line.setAttribute('stroke-width', String(settings.strokeWidth));
    line.setAttribute('stroke-linecap', 'butt');
    line.setAttribute('stroke-linejoin', 'round');
    line.classList.add('cf-svg-motion-line');
    svg.appendChild(line);

    const nodeGroups = settings.nodes.map((node) => {
      const group = document.createElementNS(svgNamespace, 'g');
      group.classList.add('cf-svg-motion-node');
      group.style.opacity = '0';
      group.setAttribute('data-layout-allow-occlusion', 'intentional SVG effect panel');

      const ring = document.createElementNS(svgNamespace, 'circle');
      ring.setAttribute('cx', String(node.x));
      ring.setAttribute('cy', String(node.y));
      ring.setAttribute('r', '19');
      ring.setAttribute('fill', '#101719');
      ring.setAttribute('stroke', String(settings.accent));
      ring.setAttribute('stroke-width', '5');
      group.appendChild(ring);

      const core = document.createElementNS(svgNamespace, 'circle');
      core.setAttribute('cx', String(node.x));
      core.setAttribute('cy', String(node.y));
      core.setAttribute('r', '6');
      core.setAttribute('fill', String(settings.accent));
      group.appendChild(core);

      const label = document.createElementNS(svgNamespace, 'text');
      label.setAttribute('x', String(node.x));
      label.setAttribute('y', String(Number(node.y) + (node.labelSide === 'below' ? 48 : -30)));
      label.setAttribute('text-anchor', 'middle');
      label.classList.add('cf-svg-motion-node-label');
      label.textContent = String(node.label);
      group.appendChild(label);
      svg.appendChild(group);
      return group;
    });

    panel.appendChild(svg);
    root.appendChild(panel);

    const drawAt = start + 0.38;
    timeline.fromTo(panel,
      { autoAlpha: 0, y: 24, scale: 0.97 },
      { autoAlpha: 1, y: 0, scale: 1, duration: 0.28, ease: 'power3.out' },
      start);
    timeline.fromTo([glow, line],
      { drawSVG: 0 },
      { drawSVG: '100%', duration: drawDuration, ease: 'none' },
      drawAt);
    nodeGroups.forEach((group, index) => {
      const revealAt = drawAt + drawDuration * (index / Math.max(1, nodeGroups.length - 1));
      timeline.fromTo(group,
        { autoAlpha: 0, scale: 0.55 },
        { autoAlpha: 1, scale: 1, duration: 0.22, ease: 'back.out(1.6)' },
        revealAt);
    });
    const exitDuration = Math.min(0.28, duration * 0.12);
    timeline.to(panel,
      { autoAlpha: 0, y: -10, duration: exitDuration, ease: 'power2.in' },
      start + duration - exitDuration);
  }

  function addDigitalFocusPulse(timeline, target, at, blur = 2.2, focusDuration = 0.18, totalDuration = 0.54) {
    const returnDuration = totalDuration - focusDuration;
    timeline.to(target, { filter: `blur(${blur}px)`, duration: focusDuration, ease: 'power1.in' }, at);
    timeline.to(target, { filter: 'blur(0px)', duration: returnDuration, ease: 'power2.out' }, at + focusDuration);
  }

  function addPunchIn(timeline, target, at, scale = 1.055, duration = 1.1) {
    timeline.to(target, { scale, duration: duration * 0.45, ease: 'power2.out' }, at);
    timeline.to(target, { scale: 1.018, duration: duration * 0.55, ease: 'sine.inOut' }, at + duration * 0.45);
  }

  function addDigitalPunchIn(timeline, target, cue) {
    const node = typeof target === 'string' ? document.querySelector(target) : target;
    if (!node) throw new Error('digital-punch-in target was not found');

    const start = Number(cue.start);
    const duration = Number(cue.duration);
    const peakScale = Number(cue.scale ?? 1.14);
    const settleScale = Number(cue.settleScale ?? 1.08);
    const focusX = Number(cue.focusX ?? 50);
    const focusY = Number(cue.focusY ?? 50);
    if (![start, duration, peakScale, settleScale, focusX, focusY].every(Number.isFinite)) {
      throw new Error('digital-punch-in received a non-numeric parameter');
    }
    if (start < 0 || duration < 0.4 || peakScale < 1.01 || settleScale < 1 || settleScale > peakScale) {
      throw new Error('digital-punch-in parameters are outside the supported range');
    }
    if (focusX < 0 || focusX > 100 || focusY < 0 || focusY > 100) {
      throw new Error('digital-punch-in focus must be expressed in the 0–100 range');
    }

    node.style.transformOrigin = `${focusX}% ${focusY}%`;
    const inDuration = Math.min(0.22, duration * 0.24);
    const settleDuration = Math.min(0.12, duration * 0.14);
    const outDuration = Math.min(0.3, duration * 0.25);
    const holdDuration = Math.max(0, duration - inDuration - settleDuration - outDuration);

    timeline.fromTo(node,
      { scale: 1 },
      { scale: peakScale, duration: inDuration, ease: 'power2.out' },
      start);
    timeline.to(node,
      { scale: settleScale, duration: settleDuration, ease: 'sine.out' },
      start + inDuration);
    timeline.to(node,
      { scale: 1, duration: outDuration, ease: 'sine.inOut' },
      start + inDuration + settleDuration + holdDuration);
  }

  function addReticleZoom(timeline, target, mount, options = {}) {
    const settings = {
      start: 1,
      duration: 2.4,
      peakScale: 1.2,
      settleScale: 1.08,
      focusX: 50,
      focusY: 40,
      reticleSize: 210,
      accent: '#caff62',
      testLabel: null,
      ...options,
    };
    const start = Number(settings.start);
    const duration = Number(settings.duration);
    const focusX = Number(settings.focusX);
    const focusY = Number(settings.focusY);
    const reticleSize = Number(settings.reticleSize);
    if (![start, duration, focusX, focusY, reticleSize].every(Number.isFinite)) {
      throw new Error('reticle-zoom received a non-numeric parameter');
    }
    if (start < 0 || duration < 1.2 || focusX < 0 || focusX > 100 || focusY < 0 || focusY > 100 || reticleSize < 100 || reticleSize > 320) {
      throw new Error('reticle-zoom parameters are outside the supported range');
    }

    addDigitalPunchIn(timeline, target, {
      start,
      duration,
      scale: Number(settings.peakScale),
      settleScale: Number(settings.settleScale),
      focusX,
      focusY,
    });

    mount.replaceChildren();
    const marker = document.createElement('div');
    marker.className = 'cf-reticle-target';
    marker.style.left = `calc(${focusX}% - ${reticleSize / 2}px)`;
    marker.style.top = `calc(${focusY}% - ${reticleSize / 2}px)`;
    marker.style.setProperty('--cf-reticle-size', `${reticleSize}px`);
    marker.style.setProperty('--cf-reticle-accent', settings.accent);
    marker.dataset.effectLabel = settings.testLabel || 'reticle-zoom';

    const ring = document.createElement('span');
    ring.className = 'cf-reticle-ring';
    const horizontal = document.createElement('span');
    horizontal.className = 'cf-reticle-crosshair-h';
    const vertical = document.createElement('span');
    vertical.className = 'cf-reticle-crosshair-v';
    const center = document.createElement('span');
    center.className = 'cf-reticle-center';
    marker.append(ring, horizontal, vertical, center);
    mount.appendChild(marker);
    if (settings.testLabel) {
      const label = document.createElement('span');
      label.className = 'cf-reticle-label';
      label.textContent = settings.testLabel;
      label.dataset.effectLabel = settings.testLabel;
      mount.appendChild(label);
    }

    timeline.fromTo(marker,
      { opacity: 0, scale: 0.72, rotation: -18 },
      { opacity: 1, scale: 1, rotation: 0, duration: 0.28, ease: 'back.out(1.45)' },
      start);
    timeline.fromTo(ring,
      { scale: 0.84, opacity: 0.55 },
      { scale: 1, opacity: 1, duration: 0.24, ease: 'power2.out' },
      start + 0.08);
    timeline.to(ring,
      { scale: 1.08, opacity: 0.72, duration: 0.32, ease: 'sine.inOut', repeat: 1, yoyo: true },
      start + 0.42);
    timeline.to(marker,
      { opacity: 0, scale: 0.92, duration: 0.2, ease: 'power1.in' },
      start + duration - 0.2);
    timeline.set(marker, { opacity: 0 }, start + duration);
    if (settings.testLabel) {
      const label = mount.querySelector('.cf-reticle-label');
      timeline.fromTo(label,
        { opacity: 0, y: -12 },
        { opacity: 1, y: 0, duration: 0.22, ease: 'power2.out' },
        start);
      timeline.to(label,
        { opacity: 0, y: -8, duration: 0.2, ease: 'power1.in' },
        start + duration - 0.2);
      timeline.set(label, { opacity: 0 }, start + duration);
    }
  }

  function addCrtMonitorFrame(timeline, target, mount, options = {}) {
    const settings = {
      start: 0.1,
      duration: 4.3,
      bandDuration: 3.2,
      accent: '#39ff6a',
      testLabel: null,
      ...options,
    };
    const start = Number(settings.start);
    const duration = Number(settings.duration);
    const bandDuration = Number(settings.bandDuration);
    const accent = String(settings.accent);
    const stage = typeof target === 'string' ? document.querySelector(target) : target;
    const root = stage?.closest('#root');
    if (!stage || !mount || !root) throw new Error('crt-monitor-frame requires a video stage inside #root');
    if (![start, duration, bandDuration].every(Number.isFinite)) throw new Error('crt-monitor-frame timing must be numeric');
    if (start < 0 || duration < 1.8 || bandDuration < 0.8 || bandDuration > duration - 0.5) {
      throw new Error('crt-monitor-frame timing is outside the supported range');
    }
    if (!/^#[0-9a-f]{6}$/i.test(accent)) throw new Error('crt-monitor-frame accent must be a six-digit hex color');

    root.classList.add('cf-crt-active');
    mount.replaceChildren();
    mount.style.setProperty('--cf-crt-accent', accent);

    const bezel = document.createElement('div');
    bezel.className = 'cf-crt-bezel';
    bezel.setAttribute('aria-hidden', 'true');
    const glass = document.createElement('div');
    glass.className = 'cf-crt-glass';
    glass.setAttribute('aria-hidden', 'true');
    const scanlines = document.createElement('span');
    scanlines.className = 'cf-crt-scanlines';
    const band = document.createElement('span');
    band.className = 'cf-crt-rolling-band';
    band.setAttribute('data-layout-allow-overflow', '');
    const reflection = document.createElement('span');
    reflection.className = 'cf-crt-reflection';
    glass.append(scanlines, band, reflection);

    const plate = document.createElement('span');
    plate.className = 'cf-crt-nameplate';
    plate.textContent = settings.testLabel || 'MONITOR 01';
    plate.dataset.effectLabel = settings.testLabel || 'crt-monitor-frame';
    const led = document.createElement('span');
    led.className = 'cf-crt-led';
    led.setAttribute('aria-hidden', 'true');
    mount.append(bezel, glass, plate, led);

    const end = start + duration;
    timeline.fromTo(stage,
      { scale: 1, yPercent: 0 },
      { scale: 0.92, yPercent: -1.6, duration: 0.56, ease: 'power3.out' },
      start);
    timeline.fromTo(mount,
      { autoAlpha: 0, scale: 0.99 },
      { autoAlpha: 1, scale: 1, duration: 0.28, ease: 'power2.out' },
      start);
    timeline.fromTo(glass,
      { opacity: 0 },
      { opacity: 1, duration: 0.2, ease: 'none' },
      start + 0.12);
    timeline.fromTo(band,
      { yPercent: -100 },
      { yPercent: 700, duration: bandDuration, ease: 'none' },
      start + 0.34);
    timeline.fromTo(led,
      { opacity: 0.42, scale: 0.78, backgroundColor: '#16271b' },
      { opacity: 1, scale: 1, backgroundColor: accent, duration: 0.2, ease: 'back.out(1.4)' },
      start + 0.32);
    timeline.to(led,
      { opacity: 0.48, duration: 0.34, ease: 'sine.inOut', repeat: 1, yoyo: true },
      start + 0.7);
    timeline.to(stage,
      { scale: 1, yPercent: 0, duration: 0.22, ease: 'power2.in' },
      end - 0.22);
    timeline.to(mount,
      { autoAlpha: 0, duration: 0.18, ease: 'none' },
      end - 0.18);
  }

  function addCrtChannelSwitch(timeline, target, mount, options = {}) {
    const settings = {
      start: 0.9,
      switchDuration: 1.25,
      dock: { x: 68, y: 30, scale: 0.46 },
      accent: '#39ff6a',
      channelLabel: 'CANAL 02',
      testLabel: null,
      ...options,
    };
    const stage = typeof target === 'string' ? document.querySelector(target) : target;
    const root = stage?.closest('#root');
    const frame = queryLocal(mount, '#cf-crt-channel-frame');
    const glass = mount?.querySelector('.cf-crt-channel-glass');
    const noise = queryLocal(mount, '#cf-crt-channel-noise');
    const wipe = queryLocal(mount, '#cf-crt-channel-wipe');
    const label = queryLocal(mount, '#cf-crt-channel-test');
    const start = Number(settings.start);
    const duration = Number(settings.switchDuration);
    const dock = settings.dock || {};
    const dockX = Number(dock.x);
    const dockY = Number(dock.y);
    const dockScale = Number(dock.scale);
    const accent = String(settings.accent);
    if (!timeline || !stage || !root || !mount || !frame || !glass || !noise || !wipe) {
      throw new Error('crt-channel-switch requires a video stage and its CRT overlay nodes inside #root');
    }
    if (![start, duration, dockX, dockY, dockScale].every(Number.isFinite) || start < 0.55 || duration < 0.7 || duration > 2.2) {
      throw new Error('crt-channel-switch timing or dock values are outside the supported range');
    }
    if (dockX < 0 || dockX > 100 || dockY < 0 || dockY > 100 || dockScale < 0.32 || dockScale > 0.72) {
      throw new Error('crt-channel-switch dock values are outside the supported range');
    }
    if (!/^#[0-9a-f]{6}$/i.test(accent) || !/^[A-Z0-9 -]{1,20}$/.test(String(settings.channelLabel))) {
      throw new Error('crt-channel-switch accent or channel label is invalid');
    }

    root.classList.add('cf-crt-active');
    mount.style.setProperty('--cf-crt-channel-accent', accent);
    mount.style.setProperty('--cf-crt-accent', accent);
    const channel = queryLocal(mount, '#cf-crt-channel-name');
    if (channel) channel.textContent = String(settings.channelLabel);
    if (label) {
      if (settings.testLabel) {
        label.textContent = String(settings.testLabel);
        label.dataset.effectLabel = String(settings.testLabel);
      } else {
        label.remove();
      }
    }

    const frameElements = mount.querySelectorAll('.cf-crt-channel-bezel, .cf-crt-channel-glass, .cf-crt-channel-led, #cf-crt-channel-noise, #cf-crt-channel-wipe');
    frameElements.forEach((node) => { node.dataset.layoutIgnore = ''; });
    frame.setAttribute('aria-label', `Monitor CRT ${settings.channelLabel}`);
    const intro = Math.max(0.12, start - 0.38);
    const end = start + duration;
    const move = {
      scale: dockScale,
      xPercent: dockX - 50,
      yPercent: dockY - 50,
      duration,
      ease: 'power3.inOut',
    };

    timeline.fromTo(stage,
      { scale: 1, xPercent: 0, yPercent: 0 },
      { scale: 0.92, xPercent: 0, yPercent: 0, duration: 0.34, ease: 'power3.out' },
      intro);
    timeline.fromTo(frame,
      { opacity: 0, scale: 1, xPercent: 0, yPercent: 0 },
      { opacity: 1, scale: 0.92, xPercent: 0, yPercent: 0, duration: 0.32, ease: 'power2.out' },
      intro + 0.04);
    timeline.fromTo(glass,
      { opacity: 0 },
      { opacity: 1, duration: 0.22, ease: 'none' },
      intro + 0.1);
    if (label && settings.testLabel) {
      timeline.fromTo(label,
        { opacity: 0, y: -12 },
        { opacity: 1, y: 0, duration: 0.22, ease: 'power3.out' },
        intro + 0.08);
    }

    timeline.fromTo(noise,
      { opacity: 0 },
      { opacity: 0.94, duration: 0.06, ease: 'none' },
      start);
    timeline.to(noise,
      { opacity: 0.62, duration: 0.18, ease: 'none' },
      start + 0.06);
    timeline.fromTo(noise,
      { backgroundPosition: '0px 0px, 0px 0px, 0px 0px' },
      { backgroundPosition: '45px -76px, -31px 58px, 0px -62px', duration, ease: 'steps(12)' },
      start);
    timeline.fromTo(wipe,
      { opacity: 0, yPercent: -120 },
      { opacity: 1, yPercent: 840, duration: duration * 0.78, ease: 'none' },
      start + 0.04);
    timeline.to(wipe,
      { opacity: 0, duration: 0.12, ease: 'none' },
      end - 0.13);
    timeline.to(stage, move, start);
    timeline.to(frame, { ...move, opacity: 1 }, start);
    timeline.to(stage,
      { filter: 'grayscale(1) contrast(1.3) brightness(0.68)', duration: 0.08, ease: 'none' },
      start + 0.02);
    timeline.to(stage,
      { filter: 'none', duration: 0.14, ease: 'none' },
      end - 0.14);
    timeline.to(noise,
      { opacity: 0, duration: 0.15, ease: 'none' },
      end - 0.15);
  }

  function addRunwayClearance(timeline, mount, options = {}) {
    const settings = {
      transitionStart: 0.68,
      switchDuration: 1.0,
      introStart: null,
      holdStart: 1.55,
      releaseStart: 3.42,
      takeoffDuration: 0.72,
      accent: '#39ff6a',
      testLabel: null,
      clipDuration: 4.5,
      ...options,
    };
    const root = mount?.closest('#root');
    const testLabel = queryLocal(mount, '#cf-runway-test-label');
    const stopbar = queryLocal(mount, '#cf-runway-stopbar');
    const stopLights = mount?.querySelectorAll('.cf-runway-stop-light');
    const holdSign = queryLocal(mount, '#cf-runway-hold-sign');
    const releaseSign = queryLocal(mount, '#cf-runway-release-sign');
    const centerLights = mount?.querySelectorAll('.cf-runway-center-light');
    const aircraft = queryLocal(mount, '#cf-runway-aircraft');
    const shadow = queryLocal(mount, '#cf-runway-plane-shadow');
    const transitionStart = Number(settings.transitionStart);
    const switchDuration = Number(settings.switchDuration);
    const holdStart = Number(settings.holdStart);
    const releaseStart = Number(settings.releaseStart);
    const takeoffDuration = Number(settings.takeoffDuration);
    const clipDuration = Number(settings.clipDuration);
    const introStart = settings.introStart == null
      ? Math.max(0.12, transitionStart - 0.2)
      : Number(settings.introStart);
    const accent = String(settings.accent);
    if (!timeline || !mount || !root || !stopbar || !stopLights?.length || !holdSign || !releaseSign || !centerLights?.length || !aircraft || !shadow) {
      throw new Error('runway-clearance requires a complete runway overlay inside #root');
    }
    if (![transitionStart, switchDuration, holdStart, releaseStart, takeoffDuration, clipDuration, introStart].every(Number.isFinite)) {
      throw new Error('runway-clearance timings must be finite numbers');
    }
    if (!/^#[0-9a-f]{6}$/i.test(accent)) throw new Error('runway-clearance accent must be a six-digit hex color');
    if (transitionStart < 0 || switchDuration < 0.7 || switchDuration > 2.2 || holdStart < transitionStart + switchDuration + 0.08
        || releaseStart < holdStart + 0.7 || releaseStart + 0.3 + takeoffDuration > clipDuration - 0.04
        || takeoffDuration < 0.45 || takeoffDuration > 1.2 || introStart < 0 || introStart + 0.34 > clipDuration
        || (settings.introStart != null && introStart < transitionStart + switchDuration - 1e-6)) {
      throw new Error('runway-clearance transition, hold, release and takeoff must be ordered inside the clip');
    }

    root.classList.add('cf-runway-active');
    mount.style.setProperty('--cf-runway-accent', accent);
    mount.querySelectorAll('.cf-runway-decorative').forEach((node) => { node.dataset.layoutIgnore = ''; });
    if (testLabel) {
      if (settings.testLabel) {
        testLabel.textContent = String(settings.testLabel);
        testLabel.dataset.effectLabel = String(settings.testLabel);
      } else {
        testLabel.remove();
      }
    }

    const end = clipDuration;
    const runwayIntro = introStart;
    timeline.fromTo(mount,
      { autoAlpha: 0, y: 20 },
      { autoAlpha: 1, y: 0, duration: 0.34, ease: 'expo.out' },
      runwayIntro);
    timeline.fromTo(mount.querySelector('.cf-runway-heading'),
      { autoAlpha: 0, x: -22 },
      { autoAlpha: 1, x: 0, duration: 0.3, ease: 'power3.out' },
      runwayIntro + 0.08);
    timeline.fromTo(mount.querySelector('.cf-runway-lane'),
      { autoAlpha: 0, scaleY: 0.92, transformOrigin: 'center bottom' },
      { autoAlpha: 1, scaleY: 1, duration: 0.52, ease: 'power2.out' },
      runwayIntro + 0.16);
    if (testLabel && settings.testLabel) {
      timeline.fromTo(testLabel,
        { autoAlpha: 0, y: -10 },
        { autoAlpha: 1, y: 0, duration: 0.2, ease: 'back.out(1.25)' },
        runwayIntro + 0.06);
      timeline.to(testLabel,
        { autoAlpha: 0, y: -8, duration: 0.16, ease: 'power1.in' },
        end - 0.22);
    }

    const barStart = holdStart;
    timeline.fromTo(stopbar,
      { opacity: 0.25 },
      { opacity: 1, duration: 0.12, ease: 'power2.out' },
      barStart);
    stopLights.forEach((light, index) => {
      timeline.fromTo(light,
        { opacity: 0.24, scale: 0.72, backgroundColor: '#4c1115', boxShadow: '0 0 5px rgba(255,45,45,.2)' },
        { opacity: 1, scale: 1, backgroundColor: '#ff2d2d', boxShadow: '0 0 20px rgba(255,45,45,.92)', duration: 0.11, ease: 'back.out(1.25)' },
        barStart + index * 0.035);
    });
    timeline.fromTo(holdSign,
      { autoAlpha: 0, y: -10, scale: 0.97 },
      { autoAlpha: 1, y: 0, scale: 1, duration: 0.23, ease: 'power4.out' },
      holdStart + 0.04);
    timeline.to(holdSign,
      { autoAlpha: 0, y: -5, duration: 0.14, ease: 'power1.in' },
      releaseStart - 0.34);
    timeline.fromTo(releaseSign,
      { autoAlpha: 0, y: 8, scale: 0.98 },
      { autoAlpha: 1, y: 0, scale: 1, duration: 0.26, ease: 'back.out(1.2)' },
      releaseStart + 0.06);
    timeline.to(stopLights,
      { backgroundColor: '#451014', boxShadow: '0 0 0 rgba(255,45,45,0)', opacity: 0.35, duration: 0.14, ease: 'none', stagger: 0.025 },
      releaseStart);

    centerLights.forEach((light, index) => {
      timeline.fromTo(light,
        { opacity: 0.12, scale: 0.65, backgroundColor: '#122219', boxShadow: '0 0 5px rgba(57,255,106,.12)' },
        { opacity: 1, scale: 1, backgroundColor: '#39ff6a', boxShadow: '0 0 18px rgba(57,255,106,.9)', duration: 0.12, ease: 'power2.out' },
        releaseStart + 0.08 + index * 0.045);
    });
    const takeoffStart = releaseStart + 0.3;
    timeline.fromTo(shadow,
      { autoAlpha: 0, y: 0, scale: 0.85 },
      { autoAlpha: 0.65, y: -118, scale: 0.62, duration: takeoffDuration, ease: 'power2.in' },
      takeoffStart);
    timeline.fromTo(aircraft,
      { autoAlpha: 0, y: 0, scale: 0.84 },
      { autoAlpha: 1, y: -430, scale: 1.12, duration: takeoffDuration, ease: 'power2.in' },
      takeoffStart);
    timeline.to(shadow,
      { autoAlpha: 0, duration: 0.16, ease: 'sine.in' },
      takeoffStart + takeoffDuration - 0.14);
    timeline.to(aircraft,
      { autoAlpha: 0, duration: 0.12, ease: 'power1.in' },
      Math.min(end - 0.05, takeoffStart + takeoffDuration));
  }

  function addDataExitDeclaration(timeline, stage, mount, options = {}) {
    const settings = {
      start: 0.08,
      duration: 4.35,
      moveDuration: 0.38,
      booth: { x: 29.63, y: 36.46, width: 40.74, height: 40.73 },
      testLabel: null,
      ...options,
    };
    const root = mount?.closest('#root');
    const form = queryLocal(mount, '#cf-data-exit-form');
    const booth = queryLocal(mount, '#cf-data-exit-booth');
    const belt = queryLocal(mount, '#cf-data-exit-belt');
    const testLabel = queryLocal(mount, '#cf-data-exit-test-label');
    const box = settings.booth;
    if (!timeline || !stage || !mount || !root || !form || !booth || !belt || !box) {
      throw new Error('data-exit-declaration requires a complete declaration, booth and belt overlay');
    }
    const start = Number(settings.start);
    const duration = Number(settings.duration);
    const moveDuration = Number(settings.moveDuration);
    const values = [start, duration, moveDuration, Number(box.x), Number(box.y), Number(box.width), Number(box.height)];
    if (!values.every(Number.isFinite)) throw new Error('data-exit-declaration timings and booth geometry must be finite');
    if (start < 0 || duration < 1.8 || moveDuration < 0.2 || moveDuration > 0.9 || start + duration > Number(settings.clipDuration) + 1e-6) {
      throw new Error('data-exit-declaration timing must fit inside the clip');
    }
    if (box.x < 0 || box.y < 0 || box.width < 25 || box.height < 25 || box.x + box.width > 100 || box.y + box.height > 100) {
      throw new Error('data-exit-declaration booth must remain inside the frame');
    }
    const width = root.clientWidth;
    const height = root.clientHeight;
    const x = width * Number(box.x) / 100;
    const y = height * Number(box.y) / 100;
    const targetWidth = width * Number(box.width) / 100;
    const targetHeight = height * Number(box.height) / 100;
    const sourceAspect = width / height;
    const targetAspect = targetWidth / targetHeight;
    if (Math.abs(sourceAspect - targetAspect) > 0.025) {
      throw new Error('data-exit-declaration booth must preserve the source video aspect ratio');
    }

    root.classList.add('cf-data-exit-active');
    mount.style.setProperty('--cf-data-exit-accent', String(settings.accent || '#3f7f8c'));
    mount.querySelectorAll('.cf-data-exit-decorative').forEach((node) => { node.dataset.layoutIgnore = ''; });
    if (testLabel) {
      if (settings.testLabel) {
        testLabel.textContent = String(settings.testLabel);
        testLabel.dataset.effectLabel = String(settings.testLabel);
      } else {
        testLabel.remove();
      }
    }

    const end = start + duration;
    timeline.set(stage, {
      x, y, width: targetWidth, height: targetHeight,
      scale: 1, transformOrigin: 'top left', borderRadius: 5,
    }, start);
    timeline.fromTo(mount,
      { autoAlpha: 0 },
      { autoAlpha: 1, duration: 0.24, ease: 'power1.out' },
      start);
    timeline.fromTo(form,
      { autoAlpha: 0, y: -9 },
      { autoAlpha: 1, y: 0, duration: 0.22, ease: 'power2.out' },
      start + 0.02);
    timeline.fromTo(booth,
      { autoAlpha: 0, scale: 0.992 },
      { autoAlpha: 1, scale: 1, duration: 0.28, ease: 'power1.out' },
      start + 0.08);
    timeline.fromTo(belt,
      { autoAlpha: 0, y: 5 },
      { autoAlpha: 1, y: 0, duration: 0.25, ease: 'power1.out' },
      start + 0.12);
    timeline.fromTo(stage,
      { scale: 0.985, filter: 'brightness(.96)' },
      { scale: 1, filter: 'brightness(1)', duration: moveDuration, ease: 'power1.out' },
      start + 0.04);
    if (testLabel && settings.testLabel) {
      timeline.to(testLabel,
        { autoAlpha: 0, duration: 0.16, ease: 'none' },
        end - 0.2);
    }
  }

  function addDataInspection(timeline, stage, mount, options = {}) {
    const settings = {
      baseStart: 0,
      start: 0.95,
      duration: 3.55,
      moveDuration: 0.42,
      scanStart: 1.45,
      scanDuration: 0.72,
      initialCamera: { x: 39.17, y: 34.4, width: 28.33, height: 28.44 },
      camera: { x: 20.65, y: 20.83, width: 21.67, height: 21.67 },
      initialBooth: { x: 16, y: 34.4, width: 68, height: 28.4 },
      booth: { x: 5.56, y: 20.83, width: 51.85, height: 21.67 },
      testLabel: null,
      ...options,
    };
    const root = mount?.closest('#root');
    const form = queryLocal(mount, '#cf-data-exit-form');
    const booth = queryLocal(mount, '#cf-data-inspection-booth');
    const nameplate = queryLocal(mount, '#cf-data-inspection-nameplate');
    const gantry = queryLocal(mount, '#cf-data-inspection-gantry');
    const monitor = queryLocal(mount, '#cf-data-inspection-monitor');
    const laptop = mount?.querySelector('.cf-inspection-laptop');
    const tool = mount?.querySelector('.cf-inspection-tool');
    const slot = mount?.querySelector('.cf-inspection-model-slot');
    const chip = mount?.querySelector('.cf-inspection-model-chip');
    const scan = queryLocal(mount, '#cf-data-inspection-scan');
    const testLabel = queryLocal(mount, '#cf-data-inspection-test-label');
    const camera = settings.camera;
    const initialCamera = settings.initialCamera;
    const boothBox = settings.booth;
    const initialBooth = settings.initialBooth;
    if (!timeline || !stage || !mount || !root || !form || !booth || !nameplate || !gantry || !monitor || !laptop || !tool || !slot || !chip || !scan || !camera || !initialCamera || !boothBox || !initialBooth) {
      throw new Error('data-inspection requires the declaration, booth, monitor, scan and model-chip layers');
    }
    const values = [settings.start, settings.duration, settings.moveDuration, settings.scanStart, settings.scanDuration,
      ...[initialCamera, camera].flatMap((box) => [box.x, box.y, box.width, box.height]),
      ...[initialBooth, boothBox].flatMap((box) => [box.x, box.y, box.width, box.height])].map(Number);
    if (!values.every(Number.isFinite)) throw new Error('data-inspection timings and camera geometry must be finite');
    const [start, duration, moveDuration, scanStart, scanDuration,
      initialCameraX, initialCameraY, initialCameraWidth, initialCameraHeight,
      cameraX, cameraY, cameraWidth, cameraHeight,
      initialBoothX, initialBoothY, initialBoothWidth, initialBoothHeight,
      boothX, boothY, boothWidth, boothHeight] = values;
    if (start < 0 || duration < 2.2 || moveDuration < 0.2 || moveDuration > 0.9 || start + duration > Number(settings.clipDuration) + 1e-6) {
      throw new Error('data-inspection timing must fit inside the clip');
    }
    if (scanStart < start + moveDuration || scanDuration < 0.45 || scanDuration > 1.5 || scanStart + scanDuration > start + duration - 0.5) {
      throw new Error('data-inspection must finish the booth move before scanning and leave reading time');
    }
    for (const [name, box] of [['initial camera', [initialCameraX, initialCameraY, initialCameraWidth, initialCameraHeight]],
      ['inspection camera', [cameraX, cameraY, cameraWidth, cameraHeight]],
      ['initial booth', [initialBoothX, initialBoothY, initialBoothWidth, initialBoothHeight]],
      ['inspection booth', [boothX, boothY, boothWidth, boothHeight]]]) {
      if (box[0] < 0 || box[1] < 0 || box[2] < 18 || box[3] < 18 || box[0] + box[2] > 100 || box[1] + box[3] > 100) {
        throw new Error(`data-inspection ${name} must remain inside the vertical canvas`);
      }
    }
    const width = root.clientWidth;
    const height = root.clientHeight;
    const x = width * cameraX / 100;
    const y = height * cameraY / 100;
    const targetWidth = width * cameraWidth / 100;
    const targetHeight = height * cameraHeight / 100;
    const sourceAspect = width / height;
    const targetAspect = targetWidth / targetHeight;
    const initialAspect = (width * initialCameraWidth / 100) / (height * initialCameraHeight / 100);
    if (Math.abs(sourceAspect - targetAspect) > 0.025 || Math.abs(sourceAspect - initialAspect) > 0.025 || x < width * 0.025 || y < height * 0.025 || x + targetWidth > width * 0.975 || y + targetHeight > height * 0.975) {
      throw new Error('data-inspection camera must preserve the source aspect ratio inside safe margins');
    }

    root.classList.add('cf-data-inspection-active');
    mount.style.setProperty('--cf-data-inspection-accent', String(settings.accent || '#c8102e'));
    mount.querySelectorAll('.cf-inspection-decorative').forEach((node) => { node.dataset.layoutIgnore = ''; });
    if (testLabel) {
      if (settings.testLabel) {
        testLabel.textContent = String(settings.testLabel);
        testLabel.dataset.effectLabel = String(settings.testLabel);
      } else {
        testLabel.remove();
      }
    }
    const end = start + duration;
    timeline.set(stage, {
      x: width * initialCameraX / 100,
      y: height * initialCameraY / 100,
      width: width * initialCameraWidth / 100,
      height: height * initialCameraHeight / 100,
      scale: 1,
      transformOrigin: 'top left',
      borderRadius: 5,
    }, Number(settings.baseStart) || 0);
    const boothOffsetX = width * (initialBoothX - boothX) / 100;
    const boothOffsetY = height * (initialBoothY - boothY) / 100;
    const boothScaleX = initialBoothWidth / boothWidth;
    const boothScaleY = initialBoothHeight / boothHeight;
    timeline.set([booth, nameplate], {
      x: boothOffsetX,
      y: boothOffsetY,
      scaleX: boothScaleX,
      scaleY: boothScaleY,
      transformOrigin: 'top left',
    }, Number(settings.baseStart) || 0);
    timeline.set(mount, { autoAlpha: 1 }, Number(settings.baseStart) || 0);
    timeline.to(form, { y: -height * 0.22, autoAlpha: 0, duration: 0.32, ease: 'power2.in' }, start);
    timeline.to(stage,
      { x, y, width: targetWidth, height: targetHeight, borderRadius: 5, duration: moveDuration, ease: 'expo.inOut' },
      start);
    timeline.to([booth, nameplate],
      { x: 0, y: 0, scaleX: 1, scaleY: 1, duration: moveDuration, ease: 'expo.inOut' },
      start);
    timeline.fromTo(gantry,
      { autoAlpha: 0, y: -10 },
      { autoAlpha: 1, y: 0, duration: 0.26, ease: 'power2.out' },
      start + moveDuration * 0.96);
    timeline.fromTo(monitor,
      { autoAlpha: 0, x: 16 },
      { autoAlpha: 1, x: 0, duration: 0.3, ease: 'power1.out' },
      start + moveDuration * 0.5);
    timeline.fromTo(laptop,
      { autoAlpha: 0 },
      { autoAlpha: 1, duration: 0.24, ease: 'power1.out' },
      scanStart - 0.08);
    timeline.fromTo(tool,
      { autoAlpha: 0, scale: 0.92 },
      { autoAlpha: 1, scale: 1, duration: 0.28, ease: 'power2.out' },
      scanStart + scanDuration * 0.42);
    timeline.fromTo(slot,
      { autoAlpha: 0, scale: 0.98 },
      { autoAlpha: 1, scale: 1, duration: 0.22, ease: 'power1.out' },
      start + moveDuration * 0.5);
    timeline.fromTo(scan,
      { autoAlpha: 0, y: 0 },
      { autoAlpha: 1, y: monitor.clientHeight * 0.62, duration: scanDuration, ease: 'none' },
      scanStart);
    timeline.to(scan, { autoAlpha: 0, duration: 0.12, ease: 'none' }, scanStart + scanDuration);
    timeline.fromTo(chip,
      { autoAlpha: 0, x: 12 },
      { autoAlpha: 1, x: 0, duration: 0.28, ease: 'power2.out' },
      scanStart + scanDuration * 0.72);
    if (testLabel && settings.testLabel) {
      timeline.to(testLabel, { autoAlpha: 0, duration: 0.16, ease: 'none' }, end - 0.2);
    }
  }

  function addDataRoute(timeline, stage, mount, options = {}) {
    const settings = {
      baseStart: 0,
      start: 0.35,
      duration: 4.15,
      dockDuration: 0.48,
      internetAt: 1.32,
      barrierDuration: 0.5,
      packetStart: 1.92,
      packetDuration: 0.9,
      beltStart: 2.62,
      beltDuration: 1.25,
      beltStagger: 0.2,
      serverNameDuration: 0.72,
      echoStampAt: null,
      echoStampDuration: 0.24,
      labels: {
        computer: 'YOUR COMPUTER', border: 'BORDER', dataCentre: 'DATA CENTRE',
        internet: 'INTERNET', sheet: 'PROMPT + DATA', exit: 'EXIT', serverName: 'NODE-01', echoStamp: 'NOT LOCAL',
      },
      testLabel: null,
      ...options,
    };
    const root = mount?.closest('#root');
    const header = queryLocal(mount, '#cf-data-route-header');
    const title = queryLocal(mount, '#cf-data-route-title');
    const testLabel = queryLocal(mount, '#cf-data-route-test-label');
    const computer = queryLocal(mount, '#cf-data-route-computer');
    const echoStamp = queryLocal(mount, '#cf-data-route-echo-stamp');
    const border = queryLocal(mount, '#cf-data-route-border');
    const server = queryLocal(mount, '#cf-data-route-server');
    const internet = queryLocal(mount, '#cf-data-route-internet');
    const barrierArm = queryLocal(mount, '#cf-data-route-barrier-arm');
    const sheet = queryLocal(mount, '#cf-data-route-sheet');
    const stamp = queryLocal(mount, '#cf-data-route-exit-stamp');
    const serverLights = mount?.querySelector('.cf-data-route-server-lights');
    const serverName = queryLocal(mount, '#cf-data-route-server-name');
    const beltSheets = [...(mount?.querySelectorAll('.cf-data-route-belt-sheet') || [])];
    if (!timeline || !stage || !mount || !root || !header || !title || !computer || !echoStamp || !border || !server || !internet || !barrierArm || !sheet || !stamp || !serverLights || !serverName || beltSheets.length !== 3) {
      throw new Error('data-route requires the route, barrier, data-sheet, destination and belt layers');
    }
    const labels = settings.labels || {};
    const start = Number(settings.start);
    const duration = Number(settings.duration);
    const dockDuration = Number(settings.dockDuration);
    const internetAt = Number(settings.internetAt);
    const barrierDuration = Number(settings.barrierDuration);
    const packetStart = Number(settings.packetStart);
    const packetDuration = Number(settings.packetDuration);
    const beltStart = Number(settings.beltStart);
    const beltDuration = Number(settings.beltDuration);
    const beltStagger = Number(settings.beltStagger);
    const serverNameDuration = Number(settings.serverNameDuration);
    const echoStampAt = settings.echoStampAt == null ? null : Number(settings.echoStampAt);
    const echoStampDuration = Number(settings.echoStampDuration);
    const timings = [start, duration, dockDuration, internetAt, barrierDuration, packetStart, packetDuration, beltStart, beltDuration, beltStagger, serverNameDuration, echoStampDuration, Number(settings.clipDuration)];
    if (echoStampAt !== null) timings.push(echoStampAt);
    if (!timings.every(Number.isFinite)) throw new Error('data-route timings must be finite numbers');
    if (start < 0 || duration < 2.8 || start + duration > Number(settings.clipDuration) + 1e-6 || dockDuration < 0.25 || dockDuration > 0.8) {
      throw new Error('data-route start, duration and dock transition must fit inside the clip');
    }
    if (internetAt < start + dockDuration + 0.1 || barrierDuration < 0.3 || barrierDuration > 0.8 || packetStart < internetAt + barrierDuration || packetDuration < 0.45 || packetDuration > 1.5) {
      throw new Error('data-route barrier must rise before the packet begins crossing');
    }
    const arrival = packetStart + packetDuration;
    const beltEnd = beltStart + beltDuration + beltStagger * (beltSheets.length - 1);
    if (beltStart < arrival - 0.1 || beltDuration < 0.5 || beltDuration > 2 || beltStagger < 0 || beltStagger > 0.45 || arrival + serverNameDuration > start + duration || beltEnd > start + duration) {
      throw new Error('data-route sheet, server name and belt events must finish in order inside the clip');
    }
    if (echoStampAt !== null && (echoStampAt < start + dockDuration + 0.4 || echoStampDuration < 0.16 || echoStampDuration > 0.5 || echoStampAt + echoStampDuration > start + duration - 0.45)) {
      throw new Error('data-route echo stamp must land after the computer appears and remain visible inside the clip');
    }
    for (const [key, defaultValue, maximum] of [
      ['computer', 'YOUR COMPUTER', 24], ['border', 'BORDER', 16], ['dataCentre', 'DATA CENTRE', 20],
      ['internet', 'INTERNET', 16], ['sheet', 'PROMPT + DATA', 24], ['exit', 'EXIT', 12], ['serverName', 'NODE-01', 20], ['echoStamp', 'NOT LOCAL', 20],
    ]) {
      const value = labels[key] ?? defaultValue;
      if (typeof value !== 'string' || value.trim().length < 1 || value.trim().length > maximum || /[\r\n]/.test(value)) {
        throw new Error(`data-route labels.${key} must be a short single line`);
      }
    }
    const accent = String(settings.accent || '#c8102e');
    if (!/^#[\da-f]{6}$/i.test(accent)) throw new Error('data-route accent must be a hexadecimal color');
    const width = root.clientWidth;
    const height = root.clientHeight;
    root.classList.add('cf-data-route-active');
    mount.style.setProperty('--cf-data-route-accent', accent);
    mount.querySelectorAll('.cf-data-route-decorative').forEach((node) => { node.dataset.layoutIgnore = ''; });
    title.textContent = 'DATA ROUTE';
    queryLocal(mount, '#cf-data-route-computer-label').textContent = labels.computer || 'YOUR COMPUTER';
    echoStamp.textContent = labels.echoStamp || 'NOT LOCAL';
    queryLocal(mount, '#cf-data-route-border-label').textContent = labels.border || 'BORDER';
    queryLocal(mount, '#cf-data-route-server-label').textContent = labels.dataCentre || 'DATA CENTRE';
    queryLocal(mount, '#cf-data-route-internet-label').textContent = labels.internet || 'INTERNET';
    queryLocal(mount, '#cf-data-route-sheet-label').textContent = labels.sheet || 'PROMPT + DATA';
    stamp.textContent = labels.exit || 'EXIT';
    serverName.textContent = '';
    if (testLabel) {
      if (settings.testLabel) {
        testLabel.textContent = String(settings.testLabel);
        testLabel.dataset.effectLabel = String(settings.testLabel);
      } else testLabel.remove();
    }
    const dock = { x: width * 0.0556, y: height * 0.055, width: width * 0.2833, height: height * 0.2844 };
    timeline.set(stage, { x: 0, y: 0, width, height, borderRadius: 0, transformOrigin: 'top left' }, Number(settings.baseStart) || 0);
    timeline.set(mount, { autoAlpha: 1 }, Number(settings.baseStart) || 0);
    timeline.to(stage, { ...dock, borderRadius: 5, duration: dockDuration, ease: 'expo.inOut' }, start);
    timeline.set(header, { autoAlpha: 1, y: 0 }, start + dockDuration + 0.15);
    timeline.fromTo([computer, border, server], { autoAlpha: 0, y: 14 }, { autoAlpha: 1, y: 0, duration: 0.32, stagger: 0.12, ease: 'power2.out' }, start + dockDuration + 0.08);
    timeline.fromTo(internet, { autoAlpha: 0, scale: 0.92 }, { autoAlpha: 1, scale: 1, duration: 0.18, ease: 'power2.out' }, internetAt - 0.18);
    timeline.to(barrierArm, { rotation: -80, duration: barrierDuration, ease: 'power2.out' }, internetAt);
    const stampAt = arrival - 0.04;
    timeline.fromTo(sheet, { autoAlpha: 0, x: 0 }, { autoAlpha: 1, x: width * 0.42, duration: packetDuration, ease: 'none' }, packetStart);
    timeline.fromTo(stamp, { autoAlpha: 0, scale: 1.35, rotation: -18 }, { autoAlpha: 1, scale: 1, rotation: -8, duration: 0.22, ease: 'back.out(1.8)' }, stampAt);
    if (echoStampAt !== null) {
      timeline.fromTo(echoStamp, { autoAlpha: 0, xPercent: -50, scale: 1.55, rotation: -18 }, { autoAlpha: 1, xPercent: -50, scale: 1, rotation: -8, duration: echoStampDuration, ease: 'back.out(1.8)' }, echoStampAt);
      timeline.to(echoStamp, { scale: 0.97, duration: 0.08, ease: 'power1.out' }, echoStampAt + echoStampDuration);
    }
    timeline.to(serverLights, { opacity: 1, duration: 0.16, ease: 'none' }, arrival + 0.02);
    timeline.to(mount.querySelectorAll('.cf-data-route-server-light'), { backgroundColor: '#cfe6e8', boxShadow: '0 0 15px rgba(207,230,232,.72)', duration: 0.18, stagger: 0.09, ease: 'power1.out' }, arrival + 0.02);
    const typing = { progress: 0 };
    const serverNameText = labels.serverName || 'NODE-01';
    timeline.to(typing, { progress: 1, duration: serverNameDuration, ease: 'none', onUpdate: () => {
      serverName.textContent = serverNameText.slice(0, Math.max(1, Math.ceil(typing.progress * serverNameText.length)));
    } }, arrival + 0.04);
    beltSheets.forEach((beltSheet, index) => {
      timeline.fromTo(beltSheet, { autoAlpha: 0, x: -width * 0.15 }, { autoAlpha: 1, x: width * 0.94, duration: beltDuration, ease: 'none' }, beltStart + beltStagger * index);
      timeline.to(beltSheet, { autoAlpha: 0, duration: 0.08, ease: 'none' }, beltStart + beltStagger * index + beltDuration - 0.08);
    });
  }

  function addSplitFlapBoard(timeline, mount, options = {}) {
    const settings = {
      start: 0.35,
      duration: 3.8,
      flipStart: 0.65,
      stagger: 0.045,
      flipInterval: 0.18,
      fromText: 'AGUARDANDO',
      toText: 'LIBERADO',
      header: 'PROXIMO VOO',
      status: 'cleared',
      accent: '#ffb000',
      testLabel: null,
      ...options,
    };
    const start = Number(settings.start);
    const duration = Number(settings.duration);
    const flipStart = Number(settings.flipStart);
    const stagger = Number(settings.stagger);
    const flipInterval = Number(settings.flipInterval);
    const fromText = String(settings.fromText).toUpperCase();
    const toText = String(settings.toText).toUpperCase();
    const statusMap = {
      waiting: { color: '#ffb000', text: 'AGUARDANDO', glow: '0 0 15px rgba(255,176,0,.64)' },
      denied: { color: '#ff2d2d', text: 'NEGADO', glow: '0 0 15px rgba(255,45,45,.68)' },
      cleared: { color: '#4dff88', text: 'LIBERADO', glow: '0 0 15px rgba(77,255,136,.64)' },
    };
    if (!mount) throw new Error('split-flap-board mount was not found');
    if (![start, duration, flipStart, stagger, flipInterval].every(Number.isFinite)) {
      throw new Error('split-flap-board timings must be numeric');
    }
    if (start < 0 || duration < 1.8 || flipStart < 0 || stagger < 0 || flipInterval < 0.12) {
      throw new Error('split-flap-board timing is outside the supported range');
    }
    if (!/^[A-Z0-9 :./-]{1,12}$/.test(fromText) || !/^[A-Z0-9 :./-]{1,12}$/.test(toText)) {
      throw new Error('split-flap-board text must use up to 12 safe uppercase characters');
    }
    if (!statusMap[settings.status]) throw new Error('split-flap-board status is invalid');
    if (!/^#[0-9a-f]{6}$/i.test(settings.accent)) throw new Error('split-flap-board accent must be a six-digit hex color');

    const count = Math.max(fromText.length, toText.length);
    const paddedFrom = fromText.padEnd(count, ' ');
    const paddedTo = toText.padEnd(count, ' ');
    const cycles = 3;
    const end = start + duration;
    const latestFinal = start + flipStart + ((count - 1) * stagger) + ((cycles - 1) * flipInterval) + 0.12;
    if (latestFinal > end - 0.35) throw new Error('split-flap-board sequence does not fit inside its duration');

    mount.replaceChildren();
    const board = document.createElement('section');
    board.className = 'cf-split-flap-board';
    board.setAttribute('aria-label', 'Letreiro split-flap');
    board.style.setProperty('--cf-split-flap-accent', settings.accent);
    const heading = document.createElement('header');
    heading.className = 'cf-split-flap-heading';
    const headingText = document.createElement('span');
    headingText.textContent = settings.header;
    heading.appendChild(headingText);
    if (settings.testLabel) {
      const label = document.createElement('strong');
      label.className = 'cf-split-flap-test-label';
      label.textContent = settings.testLabel;
      label.dataset.effectLabel = settings.testLabel;
      heading.appendChild(label);
    }

    const cells = document.createElement('div');
    cells.className = 'cf-split-flap-cells';
    const glyphs = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789';
    const flippers = [];
    for (let index = 0; index < count; index += 1) {
      const tile = document.createElement('div');
      tile.className = 'cf-split-flap-tile';
      tile.dataset.effectLabel = 'split-flap-board';
      const flipper = document.createElement('span');
      flipper.className = 'cf-split-flap-flipper';
      flipper.setAttribute('data-layout-ignore', '');
      flipper.textContent = paddedFrom[index];
      const hinge = document.createElement('span');
      hinge.className = 'cf-split-flap-hinge';
      hinge.setAttribute('aria-hidden', 'true');
      tile.append(flipper, hinge);
      cells.appendChild(tile);
      flippers.push(flipper);
    }

    const statusRow = document.createElement('footer');
    statusRow.className = 'cf-split-flap-status';
    const lamp = document.createElement('span');
    lamp.className = 'cf-split-flap-lamp';
    lamp.setAttribute('aria-hidden', 'true');
    const statusText = document.createElement('span');
    statusText.className = 'cf-split-flap-status-text';
    statusText.textContent = 'AGUARDANDO';
    statusRow.append(lamp, statusText);
    board.append(heading, cells, statusRow);
    mount.appendChild(board);

    timeline.fromTo(mount,
      { autoAlpha: 0 },
      { autoAlpha: 1, duration: 0.2, ease: 'none' },
      start);
    timeline.fromTo(board,
      { y: 24, scale: 0.985 },
      { y: 0, scale: 1, duration: 0.32, ease: 'power2.out' },
      start);
    timeline.fromTo(lamp,
      { opacity: 0.5, backgroundColor: '#ffb000' },
      { opacity: 1, backgroundColor: '#ffb000', duration: 0.24, repeat: 2, yoyo: true, ease: 'sine.inOut' },
      start + 0.18);

    for (let index = 0; index < count; index += 1) {
      const flipper = flippers[index];
      const steps = [
        glyphs[(index * 7 + 5) % glyphs.length],
        glyphs[(index * 13 + 9) % glyphs.length],
        paddedTo[index],
      ];
      for (let cycle = 0; cycle < cycles; cycle += 1) {
        const at = start + flipStart + (index * stagger) + (cycle * flipInterval);
        const nextGlyph = steps[cycle];
        timeline.to(flipper,
          { rotationX: -88, duration: 0.06, ease: 'power1.in' },
          at);
        timeline.call(() => {
          flipper.textContent = nextGlyph;
        }, [], at + 0.06);
        timeline.set(flipper, { rotationX: 90 }, at + 0.06);
        timeline.to(flipper,
          { rotationX: 0, duration: 0.06, ease: 'power1.out' },
          at + 0.06);
      }
      const settleAt = start + flipStart + (index * stagger) + ((cycles - 1) * flipInterval) + 0.12;
      timeline.fromTo(cells.children[index],
        { scaleY: 0.42 },
        { scaleY: 1, duration: 0.07, ease: 'power2.out' },
        settleAt);
    }

    const finalStatus = statusMap[settings.status];
    const statusChangeAt = latestFinal + 0.07;
    timeline.set(lamp,
      { opacity: 1, backgroundColor: finalStatus.color, boxShadow: finalStatus.glow },
      statusChangeAt);
    timeline.set(statusText, { color: finalStatus.color }, statusChangeAt);
    timeline.call(() => { statusText.textContent = finalStatus.text; }, [], statusChangeAt);
    timeline.to(board,
      { autoAlpha: 0, y: -12, duration: 0.22, ease: 'power1.in' },
      end - 0.22);
    timeline.set(mount, { autoAlpha: 0 }, end);
  }

  function addMorphSvg(timeline, target, shape, cue) {
    const node = typeof target === 'string' ? document.querySelector(target) : target;
    const destination = typeof shape === 'string' ? document.querySelector(shape) : shape;
    if (!node || !destination) throw new Error('svg-morph source or destination was not found');
    if (!global.MorphSVGPlugin || !global.gsap) throw new Error('MorphSVGPlugin is not loaded');
    const start = Number(cue.start);
    const duration = Number(cue.duration);
    if (!Number.isFinite(start) || start < 0 || !Number.isFinite(duration) || duration < 0.2) {
      throw new Error('svg-morph requires a non-negative start and duration of at least 0.2 seconds');
    }
    global.gsap.registerPlugin(global.MorphSVGPlugin);
    const tween = {
      morphSVG: { shape: destination, type: cue.type ?? 'rotational', shapeIndex: cue.shapeIndex ?? 'auto' },
      duration,
      ease: cue.ease ?? 'power2.inOut',
    };
    if (cue.opacity !== undefined) tween.opacity = cue.opacity;
    timeline.to(node, tween, start);
  }

  function addTrackedPoint(timeline, target, cue) {
    const node = typeof target === 'string' ? document.querySelector(target) : target;
    if (!node) throw new Error('point-tracking-overlay target was not found');
    const start = Number(cue.start);
    const duration = Number(cue.duration);
    const segmentStart = Number(cue.segmentStart ?? 0);
    const points = cue.points;
    if (!Number.isFinite(start) || start < 0 || !Number.isFinite(duration) || duration <= 0 || !Array.isArray(points) || !points.length) {
      throw new Error('point-tracking-overlay requires a start, duration, and point samples');
    }
    let previous = null;
    for (const point of points) {
      const time = Number(point.time);
      if (!Number.isFinite(time) || typeof point.valid !== 'boolean') throw new Error('tracking sample is invalid');
      const at = segmentStart + time;
      if (at < start - 1e-6 || at > start + duration + 1e-6) continue;
      if (!point.valid || !Number.isFinite(Number(point.x)) || !Number.isFinite(Number(point.y))) {
        timeline.set(node, { autoAlpha: 0 }, at);
        previous = null;
        continue;
      }
      const x = Number(point.x) + Number(cue.offsetX ?? 74);
      const y = Number(point.y) + Number(cue.offsetY ?? -58);
      if (!previous) {
        timeline.set(node, { x, y, autoAlpha: 1, scale: 0.8 }, at);
        timeline.to(node, { scale: 1, duration: 0.14, ease: 'back.out(1.8)' }, at);
      } else {
        timeline.to(node, { x, y, duration: Math.max(1 / 60, at - previous.time), ease: 'none' }, previous.time);
      }
      previous = { time: at, x, y };
    }
    timeline.to(node, { autoAlpha: 0, duration: 0.16, ease: 'power1.out' }, start + duration);
  }

  function addHandTracking(timeline, target, cue) {
    const root = typeof target === 'string' ? document.querySelector(target) : target;
    if (!root) throw new Error('hand-tracking-overlay target was not found');
    const start = Number(cue.start);
    const duration = Number(cue.duration);
    const segmentStart = Number(cue.segmentStart ?? 0);
    const frames = cue.frames;
    const trailSeconds = Number(cue.trailSeconds ?? 0.55);
    const trailCount = Number(cue.trailCount ?? 8);
    const anchorOffset = Number(cue.anchorOffset ?? 1.2);
    const baseSize = Number(cue.baseSize ?? 190);
    if (!Number.isFinite(start) || start < 0 || !Number.isFinite(duration) || duration < 0.4 ||
        !Number.isFinite(segmentStart) || !Array.isArray(frames) || !frames.length || frames.length > 1200 ||
        !Number.isFinite(trailSeconds) || trailSeconds < 0 || trailSeconds > 2 ||
        !Number.isInteger(trailCount) || trailCount < 1 || trailCount > 16 ||
        !Number.isFinite(anchorOffset) || anchorOffset < 0.4 || anchorOffset > 2 ||
        !Number.isFinite(baseSize) || baseSize < 40 || baseSize > 800) {
      throw new Error('hand-tracking-overlay requires a bounded window, config, and frame samples');
    }
    let previousTime = -1;
    for (const frame of frames) {
      const time = Number(frame.time);
      if (!Number.isFinite(time) || time < 0 || time > duration + 0.04 || time < previousTime || !Array.isArray(frame.hands)) {
        throw new Error('hand-tracking-overlay contains an invalid or unsorted frame sample');
      }
      previousTime = time;
      for (const hand of frame.hands) {
        if (!['Left', 'Right'].includes(hand.side) || !Array.isArray(hand.points) || hand.points.length !== 21 ||
            !Array.isArray(hand.palm) || hand.palm.length !== 2 || !Number.isFinite(Number(hand.size)) || Number(hand.size) <= 0 ||
            hand.points.some(point => !Array.isArray(point) || point.length !== 2 || !Number.isFinite(Number(point[0])) || !Number.isFinite(Number(point[1])))) {
          throw new Error('hand-tracking-overlay contains an invalid landmark set');
        }
      }
    }
    const connections = [[0, 1], [1, 2], [2, 3], [3, 4], [0, 5], [5, 6], [6, 7], [7, 8],
      [5, 9], [9, 10], [10, 11], [11, 12], [9, 13], [13, 14], [14, 15], [15, 16],
      [13, 17], [17, 18], [18, 19], [19, 20]];
    const sides = Array.from(root.querySelectorAll('.cf-hand-track-group')).map(group => ({
      side: group.getAttribute('data-side'),
      group,
      lines: Array.from(group.querySelectorAll('.cf-hand-bone')),
      joints: Array.from(group.querySelectorAll('.cf-hand-joint')),
      trails: Array.from(group.querySelectorAll('.cf-hand-trail')),
      anchor: root.querySelector('.cf-hand-anchor[data-side="' + group.getAttribute('data-side') + '"]'),
    }));
    if (!sides.length || sides.some(item => item.lines.length !== connections.length || item.joints.length !== 21 || !item.anchor)) {
      throw new Error('hand-tracking-overlay markup is incomplete');
    }
    const getHand = (frame, side) => frame.hands.find(hand => hand.side === side) ?? null;
    const interpolate = (left, right, ratio) => {
      const blendPoint = (a, b) => [Number(a[0]) + (Number(b[0]) - Number(a[0])) * ratio,
        Number(a[1]) + (Number(b[1]) - Number(a[1])) * ratio];
      return {
        points: left.points.map((point, index) => blendPoint(point, right.points[index])),
        palm: blendPoint(left.palm, right.palm),
        size: Number(left.size) + (Number(right.size) - Number(left.size)) * ratio,
      };
    };
    const renderSide = (item, time) => {
      let before = null;
      let after = null;
      for (const frame of frames) {
        const hand = getHand(frame, item.side);
        if (!hand) continue;
        if (frame.time <= time) before = { time: Number(frame.time), hand };
        else { after = { time: Number(frame.time), hand }; break; }
      }
      let hand = null;
      let visibility = 0;
      if (before && after && after.time - before.time <= 0.3) {
        const ratio = Math.max(0, Math.min(1, (time - before.time) / (after.time - before.time || 1)));
        hand = interpolate(before.hand, after.hand, ratio);
        visibility = 1;
      } else if (before && time - before.time <= 0.3) {
        hand = before.hand;
        visibility = Math.max(0, 1 - (time - before.time) / 0.3);
      } else if (after && after.time - time <= 0.3) {
        hand = after.hand;
        visibility = Math.max(0, 1 - (after.time - time) / 0.3);
      }
      if (!hand || visibility <= 0) {
        global.gsap.set([item.group, item.anchor], { autoAlpha: 0 });
        for (const trail of item.trails) trail.setAttribute('opacity', '0');
        return;
      }
      for (let index = 0; index < connections.length; index += 1) {
        const [a, b] = connections[index];
        const line = item.lines[index];
        line.setAttribute('x1', hand.points[a][0]); line.setAttribute('y1', hand.points[a][1]);
        line.setAttribute('x2', hand.points[b][0]); line.setAttribute('y2', hand.points[b][1]);
      }
      for (let index = 0; index < item.joints.length; index += 1) {
        item.joints[index].setAttribute('cx', hand.points[index][0]);
        item.joints[index].setAttribute('cy', hand.points[index][1]);
      }
      const trailFrames = frames.filter(frame => frame.time <= time && time - frame.time <= trailSeconds && getHand(frame, item.side));
      const trailHands = trailFrames.slice(-trailCount).map(frame => ({ time: Number(frame.time), hand: getHand(frame, item.side) }));
      item.trails.forEach((trail, index) => {
        const past = trailHands[index];
        if (!past) { trail.setAttribute('opacity', '0'); return; }
        trail.setAttribute('cx', past.hand.palm[0]); trail.setAttribute('cy', past.hand.palm[1]);
        trail.setAttribute('r', String(Math.max(5, Number(past.hand.size) * 0.075)));
        trail.setAttribute('opacity', String(visibility * (0.12 + 0.42 * (index + 1) / trailCount)));
      });
      global.gsap.set(item.group, { autoAlpha: visibility });
      global.gsap.set(item.anchor, {
        x: hand.palm[0], y: hand.palm[1] - anchorOffset * hand.size,
        xPercent: -50, yPercent: -100,
        scale: Math.max(0.7, Math.min(1.3, hand.size / baseSize)), autoAlpha: visibility,
      });
    };
    const proxy = { time: 0 };
    const render = () => sides.forEach(item => renderSide(item, Number(proxy.time)));
    timeline.set(root, { autoAlpha: 1 }, start);
    timeline.to(proxy, { time: Math.min(duration, Number(frames.at(-1).time)), duration, ease: 'none', onUpdate: render }, start);
    timeline.to(root, { autoAlpha: 0, duration: 0.15, ease: 'power1.out' }, start + duration - 0.15);
  }

  function addPlaneMappedText(timeline, target, cue) {
    const node = typeof target === 'string' ? document.querySelector(target) : target;
    if (!node) throw new Error('plane-mapped-text target was not found');
    const start = Number(cue.start);
    const duration = Number(cue.duration);
    if (!Number.isFinite(start) || start < 0 || !Number.isFinite(duration) || duration < 0.4) {
      throw new Error('plane-mapped-text requires a non-negative start and duration of at least 0.4 seconds');
    }
    const keyframes = Array.isArray(cue.keyframes) ? cue.keyframes : [];
    if (keyframes.length > 1800) throw new Error('plane-mapped-text tracking exceeds 1800 samples');
    const matrixValues = value => value.slice('matrix3d('.length, -1);
    let previous = null;
    for (const frame of keyframes) {
      const time = Number(frame.time);
      if (!Number.isFinite(time) || time < 0 || time > duration + 1e-6 || typeof frame.transform !== 'string' || !/^matrix3d\([\d.,eE+\-\s]+\)$/.test(frame.transform)) {
        throw new Error('plane-mapped-text tracking contains an invalid transform sample');
      }
      if (previous && time > previous.time) {
        timeline.to(node, { '--cf-plane-matrix': matrixValues(frame.transform), duration: Math.max(1 / 60, time - previous.time), ease: 'none' }, start + previous.time);
      }
      previous = { time, transform: frame.transform };
    }
    timeline.fromTo(node, { opacity: 0 }, { opacity: 1, duration: 0.18, ease: 'power2.out' }, start);
    timeline.to(node, { opacity: 0, duration: 0.16, ease: 'power1.in' }, start + duration - 0.16);
  }

  global.CineFluxEffects = Object.freeze({
    addKineticCaptions,
    addAnimatedCards,
    addPhoneCounters,
    addAudioReactiveVisualizer,
    addKineticStamp,
    addWhipPanBurst,
    addReticleZoom,
    addCrtMonitorFrame,
    addCrtChannelSwitch,
    addRunwayClearance,
    addDataExitDeclaration,
    addDataInspection,
    addDataRoute,
    addSplitFlapBoard,
    addFloatingNotifications,
    addCss3dCard,
    addFullFrameGlassSlab,
    addEditorialHeadline,
    addOrbitAnimation,
    addTimeLapseDawn,
    addLetterByLetterTitle,
    addGsapTextPlugin,
    addTitleZoom,
    addVideoInsetMorph,
    addProofWindowLayout,
    addProofFullscreenLayout,
    addMotionPath,
    addGsapEasePack,
    addGsapPhysics2D,
    addDeterministicScrambleText,
    addSvgMotion,
    addDigitalFocusPulse,
    addPunchIn,
    addDigitalPunchIn,
    addMorphSvg,
    addTrackedPoint,
    addHandTracking,
    addPlaneMappedText,
  });
}(window));
