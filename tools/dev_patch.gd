extends Node
## Patch por HTTP para desenvolvimento (v8). PRIMEIRO autoload da lista: baixa e monta o patch no _init, antes
## de o motor carregar o script dos demais autoloads e a cena principal.
## Ligado so com data/dev_patch (texto: http://<ip-do-mac>:8000/patch.pck) ou com o argumento
## --dev-patch=<url> / --dev-patch-ip=<ip> (nxlink --args). Sem nenhum dos dois: sai no primeiro `if`, sem custo.
## Falha de rede nunca monta um patch antigo. Bloqueio maximo do boot: CONNECT_MS (sem rota/servidor) ou STALL_MS
## (servidor que conecta e para de responder); download lento mas ativo vale ate CONNECT_MS + DOWNLOAD_MS.
## Log: print + user://dev_patch.log; o resultado volta a sair em [DBG6] devpatch quando o DbgTick existir.

const URL_FILE: = "user://dev_patch"
const OUT_PATH: = "user://patch.pck"
const LOG_PATH: = "user://dev_patch.log"
const CONNECT_MS: = 3000
const DOWNLOAD_MS: = 20000
const STALL_MS: = 4000
const DEFAULT_PORT: = 8000

var status: = "desligado"
var url: = ""
var bytes: = 0
var ms: = 0
var mounted: = false
var _lines: PackedStringArray = []


func _init() -> void :
	url = _find_url()
	if url == "":
		return
	var t0: = Time.get_ticks_msec()
	var err: = _download(url, OUT_PATH)
	if err != "":
		status = "falha: " + err + " (boot normal, sem patch)"
		_note("baixar %s -> %s" % [url, status])
		_remove(OUT_PATH)
	else:
		mounted = ProjectSettings.load_resource_pack(OUT_PATH, true)
		status = ("montado %d bytes" % bytes) if mounted else "pck baixado mas load_resource_pack recusou (boot normal)"
		_note("baixar %s -> %s" % [url, status])
	ms = Time.get_ticks_msec() - t0
	_note("tempo=%d ms" % ms)


func _ready() -> void :
	if url != "":
		for l in _lines:
			DbgTick._log("[DBG6] devpatch " + l)


func summary_lines() -> PackedStringArray:
	var out: PackedStringArray = []
	if url != "":
		out.append("-- patch http (dev)")
		out.append("  url=%s status=%s tempo_ms=%d" % [url, status, ms])
	return out


func _note(msg: String) -> void :
	_lines.append(msg)
	print("[DEVPATCH] " + msg)
	var f: = FileAccess.open(LOG_PATH, FileAccess.READ_WRITE if FileAccess.file_exists(LOG_PATH) else FileAccess.WRITE)
	if f != null:
		f.seek_end()
		f.store_line("%d %s" % [Time.get_unix_time_from_system(), msg])


func _remove(path: String) -> void :
	if FileAccess.file_exists(path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(path))


## Ordem: argumento da linha de comando (nxlink --args), depois o arquivo data/dev_patch.
func _find_url() -> String:
	for a in OS.get_cmdline_args() + OS.get_cmdline_user_args():
		if a.begins_with("--dev-patch="):
			return a.substr(12).strip_edges()
		if a.begins_with("--dev-patch-ip="):
			return "http://%s:%d/patch.pck" % [a.substr(15).strip_edges(), DEFAULT_PORT]
	if FileAccess.file_exists(URL_FILE):
		var line: = FileAccess.get_file_as_string(URL_FILE).strip_edges().get_slice("\n", 0).strip_edges()
		if line.begins_with("http://"):
			return line
	return ""


## http://host[:porta]/caminho -> [host, porta, caminho]; so http (sem TLS, rede local de desenvolvimento).
func _split(u: String) -> Array:
	var rest: = u.trim_prefix("http://")
	var slash: = rest.find("/")
	var hostport: = rest if slash < 0 else rest.substr(0, slash)
	var path: = "/" if slash < 0 else rest.substr(slash)
	var host: = hostport
	var port: = 80
	if hostport.contains(":"):
		host = hostport.get_slice(":", 0)
		port = int(hostport.get_slice(":", 1))
	return [host, port, path]


func _download(u: String, dest: String) -> String:
	var p: = _split(u)
	var c: = HTTPClient.new()
	var err: = c.connect_to_host(String(p[0]), int(p[1]))
	if err != OK:
		return "connect_to_host erro %d" % err
	var t0: = Time.get_ticks_msec()
	while c.get_status() == HTTPClient.STATUS_CONNECTING or c.get_status() == HTTPClient.STATUS_RESOLVING:
		c.poll()
		OS.delay_msec(10)
		if Time.get_ticks_msec() - t0 > CONNECT_MS:
			return "tempo esgotado conectando (%d ms)" % CONNECT_MS
	if c.get_status() != HTTPClient.STATUS_CONNECTED:
		return "sem conexao (status %d)" % c.get_status()
	err = c.request(HTTPClient.METHOD_GET, String(p[2]), PackedStringArray(["User-Agent: dev-patch", "Accept: */*"]))
	if err != OK:
		return "request erro %d" % err
	var t_req: = Time.get_ticks_msec()
	while c.get_status() == HTTPClient.STATUS_REQUESTING:
		c.poll()
		OS.delay_msec(10)
		if Time.get_ticks_msec() - t_req > STALL_MS:
			return "servidor conectou mas nao respondeu em %d ms" % STALL_MS
	if not c.has_response():
		return "sem resposta"
	var code: = c.get_response_code()
	if code != 200:
		return "http %d" % code
	var want: = -1
	for h in c.get_response_headers():
		if h.to_lower().begins_with("content-length:"):
			want = int(h.get_slice(":", 1).strip_edges())
	var part: = dest + ".part"
	var f: = FileAccess.open(part, FileAccess.WRITE)
	if f == null:
		return "nao abriu %s para escrita (erro %d)" % [part, FileAccess.get_open_error()]
	var got: = 0
	var t_prog: = Time.get_ticks_msec()
	while c.get_status() == HTTPClient.STATUS_BODY:
		c.poll()
		var chunk: = c.read_response_body_chunk()
		if chunk.size() > 0:
			f.store_buffer(chunk)
			got += chunk.size()
			t_prog = Time.get_ticks_msec()
		else:
			OS.delay_msec(5)
		var now: = Time.get_ticks_msec()
		if now - t_prog > STALL_MS or now - t0 > CONNECT_MS + DOWNLOAD_MS:
			f.close()
			_remove(part)
			return "download parado ou lento demais (%d de %d bytes)" % [got, want]
	f.close()
	if want >= 0 and got != want:
		_remove(part)
		return "download incompleto (%d de %d bytes)" % [got, want]
	var head: = FileAccess.open(part, FileAccess.READ)
	var magic: = head.get_buffer(4).get_string_from_ascii() if head != null else ""
	if head != null:
		head.close()
	if got < 64 or magic != "GDPC":
		_remove(part)
		return "arquivo nao e um .pck (magic '%s', %d bytes)" % [magic, got]
	_remove(dest)
	if DirAccess.rename_absolute(ProjectSettings.globalize_path(part), ProjectSettings.globalize_path(dest)) != OK:
		return "nao renomeou o arquivo baixado"
	bytes = got
	return ""
