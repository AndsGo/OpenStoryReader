(() => {
  const $ = id => document.getElementById(id);
  let dark = false;
  try { dark = localStorage.getItem('openstoryreader.theme') === 'dark'; } catch {}
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';

  let lang = '';
  try { lang = localStorage.getItem('openstoryreader.language') || ''; } catch {}
  const zh = (lang || navigator.language || '').toLowerCase().startsWith('zh');
  document.documentElement.lang = zh ? 'zh-CN' : 'en';

  const t = zh ? {
    sub: '家庭绘本馆 · 请输入共享密码进入',
    user: '用户名',
    pass: '访问密码',
    show: '显示',
    hide: '隐藏',
    submit: '登录进入书架',
    busy: '正在验证…',
    hint: '也可在主机点击「手机/平板阅读」扫码免密直接打开。',
    bad: '用户名或密码不正确，请核对后再试。',
    net: '连接失败，请确认设备在同一局域网内并重试。',
  } : {
    sub: 'Family Library · Enter shared password to continue',
    user: 'Username',
    pass: 'Password',
    show: 'Show',
    hide: 'Hide',
    submit: 'Sign in',
    busy: 'Signing in…',
    hint: 'You can also scan the QR code from Phone & tablet on the host to open without typing a password.',
    bad: 'Incorrect username or password.',
    net: 'Unable to reach the server. Check your network and try again.',
  };

  $('loginSub').textContent = t.sub;
  $('userLabel').textContent = t.user;
  $('passLabel').textContent = t.pass;
  $('togglePass').textContent = t.show;
  $('loginSubmit').textContent = t.submit;
  $('loginHint').textContent = t.hint;

  $('togglePass').onclick = () => {
    const input = $('password');
    const showing = input.type === 'text';
    input.type = showing ? 'password' : 'text';
    $('togglePass').textContent = showing ? t.show : t.hide;
    input.focus();
  };

  $('loginForm').onsubmit = async event => {
    event.preventDefault();
    const err = $('loginError');
    const btn = $('loginSubmit');
    err.hidden = true;
    btn.disabled = true;
    btn.textContent = t.busy;
    try {
      const res = await fetch('/login', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
          username: $('username').value.trim(),
          password: $('password').value,
        }),
      });
      if (res.ok) {
        location.replace('/');
        return;
      }
      err.textContent = t.bad;
      err.hidden = false;
      $('password').select();
    } catch {
      err.textContent = t.net;
      err.hidden = false;
    } finally {
      btn.disabled = false;
      btn.textContent = t.submit;
    }
  };
})();
