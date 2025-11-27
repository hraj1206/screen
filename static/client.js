// static/client.js -- Socket.IO client (token via query string, debug helpers)
(function(){
  const params = new URLSearchParams(window.location.search);
  const token = params.get('token') || '';
  const img = document.getElementById('stream');

  // connect using query string so token is sent as request args
  // (some networks/proxies strip auth payloads)
  const socketUrl = `/?token=${encodeURIComponent(token)}`;
  const socket = io(socketUrl);

  window._socket = socket; // expose for debug
  const socketStateEl = document.getElementById('socketState');

  socket.on('connect', () => {
    socketStateEl.textContent = 'connected';
    console.log('Socket connected - id:', socket.id);
  });
  socket.on('disconnect', () => {
    socketStateEl.textContent = 'disconnected';
    console.log('Socket disconnected');
  });

  socket.on('connect_error', (err) => {
    console.error('Socket connect_error', err);
  });

  // Helpers to get normalized coordinates relative to the displayed image
  function getNormCoords(event) {
    const rect = img.getBoundingClientRect();
    const clientX = event.clientX !== undefined ? event.clientX : (event.touches && event.touches[0].clientX);
    const clientY = event.clientY !== undefined ? event.clientY : (event.touches && event.touches[0].clientY);
    const x = (clientX - rect.left) / rect.width;
    const y = (clientY - rect.top) / rect.height;
    return { x: Math.max(0, Math.min(1, x)), y: Math.max(0, Math.min(1, y)) };
  }

  // Mouse move (throttle)
  let lastMove = 0;
  const moveThrottle = 16;
  img.addEventListener('mousemove', (e) => {
    const now = Date.now();
    if (now - lastMove < moveThrottle) return;
    lastMove = now;
    const p = getNormCoords(e);
    socket.emit('mouse_move', p);
  });

  // Click
  img.addEventListener('click', (e) => {
    socket.emit('click', { button: 'left' });
  });

  // Mouse down/up for drag
  img.addEventListener('mousedown', (e) => {
    socket.emit('mouse_down', { button: 'left' });
  });
  window.addEventListener('mouseup', (e) => {
    socket.emit('mouse_up', { button: 'left' });
  });

  // Scroll (wheel)
  img.addEventListener('wheel', (e) => {
    e.preventDefault();
    socket.emit('scroll', { dx: 0, dy: Math.sign(e.deltaY) * -120 });
  }, { passive: false });

  // Keyboard events: enable after clicking the image
  let keyboardEnabled = false;
  img.tabIndex = 0;
  img.addEventListener('click', () => { img.focus(); keyboardEnabled = true; });
  img.addEventListener('blur', () => { keyboardEnabled = false; });

  window.addEventListener('keydown', (e) => {
    if (!keyboardEnabled) return;
    e.preventDefault();
    const key = mapKey(e);
    socket.emit('key_down', { key });
    if (e.key && e.key.length === 1) {
      socket.emit('type_text', { text: e.key });
    }
  });
  window.addEventListener('keyup', (e) => {
    if (!keyboardEnabled) return;
    e.preventDefault();
    const key = mapKey(e);
    socket.emit('key_up', { key });
  });

  function mapKey(e){
    if (e.key === ' ') return 'space';
    if (e.key === 'Escape') return 'esc';
    return e.key.toLowerCase();
  }

  // Apply controls (fps/scale/quality)
  document.getElementById('apply').addEventListener('click', () => {
    const fps = document.getElementById('fps').value;
    const scale = document.getElementById('scale').value;
    const quality = document.getElementById('quality').value;
    img.src = `/video_feed?token=${encodeURIComponent(token)}&fps=${fps}&scale=${scale}&quality=${quality}`;
  });

  // Debug helpers
  window.debug = {
    socket,
    sendTest: () => {
      console.log('sending test events via socket.emit');
      socket.emit('mouse_move', { x:0.5, y:0.5 });
      socket.emit('click', { button:'left' });
    },
    enableInputCapture: () => {
      console.log('call this after connection to enable input capture (already on by default after clicking image).');
    }
  };
})();
