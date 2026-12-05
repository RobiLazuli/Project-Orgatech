<script lang="ts">
  import { onMount } from 'svelte';
  import { CalendarDays, CheckCircle2, ClipboardList, LogIn, LogOut, Megaphone, Users, ShieldCheck, Clock3, MapPin, Plus, RefreshCw } from 'lucide-svelte';

  type User = { id: number; name: string; email: string; role: 'admin' | 'member' };
  type Activity = { id: number; title: string; description: string; location: string; starts_at: string; ends_at: string; my_status?: string };
  type Announcement = { id: number; title: string; body: string; created_at: string; is_public?: boolean };
  let user = $state<User | null>(null);
  let csrf = $state('');
  let loading = $state(true);
  let busy = $state(false);
  let error = $state('');
  let message = $state('');
  let email = $state('');
  let password = $state('');
  let activities = $state<Activity[]>([]);
  let announcements = $state<Announcement[]>([]);
  let members = $state<{id:number;name:string;email:string;role:string;is_active:number}[]>([]);
  let tab = $state('overview');
  let org = $state({name:'Orgatech',description:'Portal Informasi dan Presensi Organisasi'});
  let newActivity = $state({title:'',description:'',location:'',starts_at:'',ends_at:''});
  let newAnnouncement = $state({title:'',body:'',is_public:true});
  let newMember = $state({name:'',email:'',password:'',role:'member'});

  async function api(path:string, options:RequestInit = {}) {
    const headers = new Headers(options.headers || {});
    if (options.body) headers.set('Content-Type','application/json');
    if (csrf && options.method && options.method !== 'GET') headers.set('X-CSRF-Token',csrf);
    const response = await fetch('/api'+path,{...options,headers,credentials:'same-origin'});
    const data = await response.json().catch(()=>({}));
    if (!response.ok) throw new Error(data.error || 'Permintaan gagal.');
    return data;
  }
  async function load() {
    error = '';
    try {
      const publicData = await api('/public/overview');
      org = publicData.organization;
      announcements = publicData.announcements || [];
      activities = publicData.activities || [];
      const token = await api('/auth/csrf');
      csrf = token.csrf_token;
      try {
        const me = await api('/auth/me');
        user = me.user;
        await refreshPrivate();
      } catch { user = null; }
    } catch (e) { error = e instanceof Error ? e.message : 'Gagal memuat data.'; }
    finally { loading = false; }
  }
  async function refreshPrivate() {
    const [a, n] = await Promise.all([api('/activities'),api('/announcements')]);
    activities = a.activities || [];
    announcements = n.announcements || [];
    if (user?.role === 'admin') {
      const m = await api('/members');
      members = m.members || [];
    }
  }
  async function login() {
    busy = true; error=''; message='';
    try {
      const result = await api('/auth/login',{method:'POST',body:JSON.stringify({email,password})});
      user = result.user; csrf = result.csrf_token; password='';
      await refreshPrivate();
      message = 'Berhasil masuk. Selamat datang di Orgatech!';
    } catch(e) { error = e instanceof Error ? e.message : 'Login gagal.'; }
    finally { busy=false; }
  }
  async function logout() {
    try { await api('/auth/logout',{method:'POST',body:'{}'}); user=null; csrf=''; members=[]; await load(); }
    catch(e) { error=e instanceof Error?e.message:'Logout gagal.'; }
  }
  async function createActivity() {
    busy=true; error=''; message='';
    try { await api('/activities',{method:'POST',body:JSON.stringify(newActivity)}); newActivity={title:'',description:'',location:'',starts_at:'',ends_at:''}; await refreshPrivate(); message='Kegiatan berhasil ditambahkan.'; }
    catch(e){error=e instanceof Error?e.message:'Gagal menyimpan kegiatan.';} finally{busy=false;}
  }
  async function markAttendance(id:number,status:string) {
    error=''; message='';
    const note = status === 'present' ? 'Hadir melalui portal Orgatech' : (window.prompt(status === 'sick' ? 'Masukkan keterangan sakit:' : 'Masukkan alasan izin:') || '').trim();
    if (!note) return;
    try { await api('/activities/'+id+'/attendance',{method:'POST',body:JSON.stringify({status,note})}); await refreshPrivate(); message='Presensi berhasil dicatat.'; }
    catch(e){error=e instanceof Error?e.message:'Presensi gagal.';}
  }
  async function createAnnouncement() {
    busy=true; error=''; message='';
    try { await api('/announcements',{method:'POST',body:JSON.stringify(newAnnouncement)}); newAnnouncement={title:'',body:'',is_public:true}; await refreshPrivate(); message='Pengumuman berhasil diterbitkan.'; }
    catch(e){error=e instanceof Error?e.message:'Gagal menerbitkan pengumuman.';} finally{busy=false;}
  }
  async function createMember() {
    busy=true; error=''; message='';
    try { await api('/members',{method:'POST',body:JSON.stringify(newMember)}); newMember={name:'',email:'',password:'',role:'member'}; await refreshPrivate(); message='Akun anggota berhasil dibuat.'; }
    catch(e){error=e instanceof Error?e.message:'Gagal membuat akun.';} finally{busy=false;}
  }
  function fmt(value:string) { return new Date(value.replace(' ','T')+'+07:00').toLocaleString('id-ID',{dateStyle:'medium',timeStyle:'short'}); }
  onMount(() => { void load(); });
</script>

<svelte:head>
  <title>{org.name} — Portal Organisasi</title>
  <meta name="description" content="Portal informasi, kegiatan, anggota, dan presensi organisasi." />
</svelte:head>

<header class="sticky top-0 z-20 border-b border-blue-100 bg-white/95 backdrop-blur">
  <div class="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
    <a href="/" class="flex items-center gap-3 no-underline">
      <span class="grid h-10 w-10 place-items-center rounded-xl bg-blue-600 text-white"><ShieldCheck size={23}/></span>
      <span><strong class="block text-lg leading-tight text-blue-950">{org.name}</strong><small class="text-xs text-slate-500">Portal Organisasi</small></span>
    </a>
    {#if user}
      <div class="flex items-center gap-3">
        <span class="hidden text-right sm:block"><strong class="block text-sm">{user.name}</strong><small class="text-xs capitalize text-slate-500">{user.role==='admin'?'Pengurus':'Anggota'}</small></span>
        <button class="btn-outline !px-3 !py-2" onclick={logout}><LogOut size={16}/><span class="hidden sm:inline">Keluar</span></button>
      </div>
    {:else}
      <a class="btn-primary !px-4 !py-2" href="#login"><LogIn size={16}/> Masuk</a>
    {/if}
  </div>
</header>

<main class="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:py-12">
  {#if loading}
    <div class="grid min-h-64 place-items-center text-blue-700"><RefreshCw class="animate-spin" size={28}/></div>
  {:else}
    <section class="hero">
      <div class="relative z-10 max-w-3xl">
        <span class="mb-4 inline-flex items-center gap-2 rounded-full bg-white/15 px-3 py-1 text-xs font-semibold ring-1 ring-white/30"><ShieldCheck size={14}/> SATU ORGANISASI, SATU PLATFORM</span>
        <h1 class="text-4xl font-extrabold tracking-tight sm:text-5xl">Kelola organisasi<br/><span class="text-blue-200">lebih mudah bersama.</span></h1>
        <p class="mt-5 max-w-2xl text-base leading-7 text-blue-50 sm:text-lg">{org.description}. Pantau informasi, jadwal kegiatan, dan presensi anggota dalam satu portal.</p>
        <a href={user?'#dashboard':'#login'} class="mt-7 inline-flex items-center gap-2 rounded-xl bg-white px-5 py-3 font-bold text-blue-700 shadow-lg transition hover:-translate-y-0.5">Mulai sekarang <LogIn size={17}/></a>
      </div>
      <div class="hero-mark"><Users size={112} strokeWidth={1.1}/></div>
    </section>

    {#if error}<div class="alert-error mt-6" role="alert">{error}</div>{/if}
    {#if message}<div class="alert-success mt-6" role="status">{message}</div>{/if}

    {#if !user}
      <section class="mt-10 grid gap-6 lg:grid-cols-[1.1fr_.9fr]">
        <div>
          <h2 class="section-title">Informasi organisasi</h2>
          <p class="mt-1 text-sm text-slate-500">Pengumuman dan agenda terbaru untuk seluruh anggota.</p>
          <div class="mt-5 grid gap-4">
            {#each announcements as item}
              <article class="panel"><div class="flex items-center gap-2 text-xs font-semibold text-blue-600"><Megaphone size={15}/> PENGUMUMAN</div><h3 class="mt-2 font-bold text-slate-900">{item.title}</h3><p class="mt-2 whitespace-pre-wrap text-sm leading-6 text-slate-600">{item.body}</p><small class="mt-3 block text-slate-400">{fmt(item.created_at)}</small></article>
            {:else}<div class="panel text-sm text-slate-500">Belum ada pengumuman.</div>{/each}
          </div>
          <h2 class="section-title mt-9">Agenda kegiatan</h2>
          <div class="mt-4 grid gap-3">
            {#each activities as item}
              <article class="panel flex gap-3"><span class="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-blue-50 text-blue-600"><CalendarDays/></span><div><h3 class="font-bold">{item.title}</h3><p class="mt-1 text-sm text-slate-500">{fmt(item.starts_at)} · {item.location || 'Lokasi menyusul'}</p></div></article>
            {:else}<div class="panel text-sm text-slate-500">Belum ada kegiatan mendatang.</div>{/each}
          </div>
        </div>
        <div id="login" class="panel h-fit lg:sticky lg:top-24">
          <span class="grid h-12 w-12 place-items-center rounded-2xl bg-blue-600 text-white"><LogIn/></span>
          <h2 class="mt-4 text-2xl font-extrabold text-slate-950">Masuk ke Orgatech</h2>
          <p class="mt-1 text-sm text-slate-500">Gunakan akun yang diberikan oleh pengurus organisasi.</p>
          <form class="mt-6 grid gap-4" onsubmit={(e)=>{e.preventDefault();login();}}>
            <label class="field-label">Email<input class="field" type="email" bind:value={email} placeholder="nama@email.com" required autocomplete="username"/></label>
            <label class="field-label">Kata sandi<input class="field" type="password" bind:value={password} placeholder="Masukkan kata sandi" required autocomplete="current-password"/></label>
            <button class="btn-primary w-full justify-center" disabled={busy}>{busy?'Memproses...':'Masuk'}</button>
          </form>
          <p class="mt-4 text-xs leading-5 text-slate-400">Belum memiliki akun? Hubungi administrator organisasi untuk dibuatkan akun.</p>
        </div>
      </section>
    {:else}
      <section id="dashboard" class="mt-9">
        <div class="flex flex-wrap items-end justify-between gap-3"><div><p class="text-sm font-semibold text-blue-600">DASHBOARD</p><h2 class="mt-1 text-3xl font-extrabold">Halo, {user.name.split(' ')[0]}!</h2><p class="mt-1 text-sm text-slate-500">Berikut informasi kegiatan organisasi.</p></div><button class="btn-outline" onclick={refreshPrivate}><RefreshCw size={16}/> Segarkan</button></div>
        <nav class="mt-6 flex flex-wrap gap-2">
          {#each [{id:'overview',label:'Ringkasan',icon:ClipboardList},{id:'activities',label:'Kegiatan & Presensi',icon:CalendarDays},{id:'announcements',label:'Pengumuman',icon:Megaphone},...(user.role==='admin'?[{id:'members',label:'Anggota',icon:Users},{id:'manage',label:'Kelola',icon:Plus}]:[])] as item}
            {@const TabIcon = item.icon}
            <button class:active-tab={tab===item.id} class="tab-btn" onclick={()=>tab=item.id}><TabIcon size={16}/>{item.label}</button>
          {/each}
        </nav>
        {#if tab==='overview'}
          <div class="mt-6 grid gap-4 sm:grid-cols-3">
            <div class="stat"><Users class="text-blue-600"/><strong>{members.length || '—'}</strong><span>Data anggota {user.role==='admin'?'terdaftar':'organisasi'}</span></div>
            <div class="stat"><CalendarDays class="text-blue-600"/><strong>{activities.length}</strong><span>Kegiatan tersedia</span></div>
            <div class="stat"><Megaphone class="text-blue-600"/><strong>{announcements.length}</strong><span>Pengumuman</span></div>
          </div>
          <div class="panel mt-5"><h3 class="font-bold">Akses cepat</h3><p class="mt-1 text-sm text-slate-500">Gunakan menu Kegiatan & Presensi untuk mencatat kehadiran dan melihat agenda.</p><button class="btn-primary mt-4" onclick={()=>tab='activities'}>Lihat kegiatan <CalendarDays size={16}/></button></div>
        {:else if tab==='activities'}
          <div class="mt-5 grid gap-4">
            {#each activities as item}
              <article class="panel">
                <div class="flex flex-wrap items-start justify-between gap-3"><div><h3 class="text-lg font-bold">{item.title}</h3><p class="mt-1 text-sm text-slate-500">{item.description}</p><p class="mt-3 flex flex-wrap gap-3 text-xs text-slate-500"><span class="inline-flex items-center gap-1"><Clock3 size={14}/>{fmt(item.starts_at)}</span><span class="inline-flex items-center gap-1"><MapPin size={14}/>{item.location||'Lokasi menyusul'}</span></p></div>{#if item.my_status}<span class="rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">Status: {item.my_status}</span>{/if}</div>
                {#if user.role==='member'}<div class="mt-4 flex flex-wrap gap-2"><button class="btn-primary" onclick={()=>markAttendance(item.id,'present')}><CheckCircle2 size={16}/> Hadir</button><button class="btn-outline" onclick={()=>markAttendance(item.id,'excused')}>Ajukan izin</button><button class="btn-outline" onclick={()=>markAttendance(item.id,'sick')}>Sakit</button></div>{:else}<p class="mt-4 text-xs text-blue-600">Mode pengurus: kelola data kegiatan melalui menu Kelola.</p>{/if}
              </article>
            {:else}<div class="panel text-sm text-slate-500">Belum ada kegiatan yang dijadwalkan.</div>{/each}
          </div>
        {:else if tab==='announcements'}
          <div class="mt-5 grid gap-4">{#each announcements as item}<article class="panel"><h3 class="font-bold">{item.title}</h3><p class="mt-2 whitespace-pre-wrap text-sm leading-6 text-slate-600">{item.body}</p><small class="mt-3 block text-slate-400">{fmt(item.created_at)}</small></article>{:else}<div class="panel text-sm text-slate-500">Belum ada pengumuman.</div>{/each}</div>
        {:else if tab==='members' && user.role==='admin'}
          <div class="panel mt-5 overflow-x-auto"><h3 class="mb-4 font-bold">Daftar anggota dan pengurus</h3><table class="w-full min-w-[540px] text-left text-sm"><thead class="border-b text-xs uppercase text-slate-400"><tr><th class="pb-3">Nama</th><th class="pb-3">Email</th><th class="pb-3">Peran</th><th class="pb-3">Status</th></tr></thead><tbody>{#each members as m}<tr class="border-b last:border-0"><td class="py-3 font-semibold">{m.name}</td><td class="py-3">{m.email}</td><td class="py-3 capitalize">{m.role}</td><td class="py-3">{m.is_active?'Aktif':'Nonaktif'}</td></tr>{/each}</tbody></table></div>
        {:else if tab==='manage' && user.role==='admin'}
          <div class="mt-5 grid gap-5 lg:grid-cols-2">
            <form class="panel grid gap-3" onsubmit={(e)=>{e.preventDefault();createActivity();}}><h3 class="font-bold">Tambah kegiatan</h3><label class="field-label">Nama kegiatan<input class="field" bind:value={newActivity.title} required/></label><label class="field-label">Deskripsi<textarea class="field" bind:value={newActivity.description} rows="2"></textarea></label><label class="field-label">Lokasi<input class="field" bind:value={newActivity.location}/></label><label class="field-label">Mulai<input class="field" type="datetime-local" bind:value={newActivity.starts_at} required/></label><label class="field-label">Selesai<input class="field" type="datetime-local" bind:value={newActivity.ends_at} required/></label><button class="btn-primary" disabled={busy}>Simpan kegiatan</button></form>
            <form class="panel grid gap-3" onsubmit={(e)=>{e.preventDefault();createAnnouncement();}}><h3 class="font-bold">Buat pengumuman</h3><label class="field-label">Judul<input class="field" bind:value={newAnnouncement.title} required/></label><label class="field-label">Isi pengumuman<textarea class="field" bind:value={newAnnouncement.body} rows="5" required></textarea></label><label class="flex items-center gap-2 text-sm"><input type="checkbox" bind:checked={newAnnouncement.is_public}/> Tampilkan ke publik</label><button class="btn-primary" disabled={busy}>Terbitkan pengumuman</button></form>
            <form class="panel grid gap-3 lg:col-span-2" onsubmit={(e)=>{e.preventDefault();createMember();}}><h3 class="font-bold">Buat akun anggota/pengurus</h3><div class="grid gap-3 sm:grid-cols-2"><label class="field-label">Nama lengkap<input class="field" bind:value={newMember.name} required/></label><label class="field-label">Email<input class="field" type="email" bind:value={newMember.email} required/></label><label class="field-label">Kata sandi awal<input class="field" type="password" bind:value={newMember.password} minlength="8" required/></label><label class="field-label">Peran<select class="field" bind:value={newMember.role}><option value="member">Anggota</option><option value="admin">Pengurus</option></select></label></div><button class="btn-primary sm:w-fit" disabled={busy}>Buat akun</button></form>
          </div>
        {/if}
      </section>
    {/if}
  {/if}
</main>

<footer class="mt-16 border-t border-blue-100 bg-white"><div class="mx-auto flex max-w-7xl flex-col gap-2 px-4 py-7 text-sm text-slate-500 sm:flex-row sm:items-center sm:justify-between sm:px-6"><span><strong class="text-blue-900">Orgatech</strong> · Portal Informasi & Presensi Organisasi</span><span>© {new Date().getFullYear()} · Dibangun untuk organisasi yang lebih terhubung.</span></div></footer>

<style>
  :global(*){box-sizing:border-box}
  .hero{position:relative;overflow:hidden;border-radius:2rem;background:linear-gradient(120deg,#1d4ed8,#2563eb 55%,#0e7490);padding:clamp(2rem,6vw,4.5rem);color:white;box-shadow:0 24px 60px -28px #1d4ed8}
  .hero-mark{position:absolute;right:7%;top:50%;display:grid;height:230px;width:230px;place-items:center;border:1px solid #ffffff33;border-radius:50%;background:#ffffff12;color:#bfdbfe;transform:translateY(-50%)}
  .panel{border:1px solid #e2e8f0;border-radius:1.25rem;background:white;padding:1.25rem;box-shadow:0 8px 24px -20px #1e3a8a}
  .section-title{font-size:1.25rem;font-weight:800;color:#0f172a}
  .field-label{display:grid;gap:.4rem;font-size:.875rem;font-weight:650;color:#334155}
  .field{width:100%;border:1px solid #cbd5e1;border-radius:.7rem;background:white;padding:.7rem .8rem;color:#0f172a;outline:none}
  .field:focus{border-color:#2563eb;box-shadow:0 0 0 3px #2563eb20}
  .btn-primary,.btn-outline,.tab-btn{display:inline-flex;align-items:center;justify-content:center;gap:.5rem;border-radius:.75rem;padding:.7rem 1rem;font-size:.875rem;font-weight:700;transition:.15s}
  .btn-primary{background:#2563eb;color:white;box-shadow:0 6px 14px -8px #1d4ed8}
  .btn-primary:hover{background:#1d4ed8;transform:translateY(-1px)}
  .btn-primary:disabled{opacity:.6;cursor:not-allowed}
  .btn-outline{border:1px solid #cbd5e1;background:white;color:#334155}
  .btn-outline:hover{border-color:#2563eb;color:#1d4ed8}
  .tab-btn{border:1px solid #e2e8f0;background:white;color:#475569}
  .tab-btn.active-tab{border-color:#2563eb;background:#eff6ff;color:#1d4ed8}
  .stat{display:grid;gap:.45rem;border:1px solid #dbeafe;border-radius:1rem;background:white;padding:1.2rem}
  .stat strong{font-size:1.8rem;font-weight:850;color:#0f172a}
  .stat span{font-size:.8rem;color:#64748b}
  .alert-error,.alert-success{border-radius:.8rem;padding:.85rem 1rem;font-size:.875rem}
  .alert-error{background:#fff1f2;color:#be123c;border:1px solid #fecdd3}
  .alert-success{background:#ecfdf5;color:#047857;border:1px solid #a7f3d0}
  @media(max-width:640px){.hero-mark{right:-100px;opacity:.2}.hero{border-radius:1.4rem}.panel{padding:1rem}}
</style>
