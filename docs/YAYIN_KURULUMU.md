# Faz-68 — Tam otonom yayın: secret ve değişken kurulumu

Bütün harici servisler **isteğe bağlıdır**. Anahtar yoksa ilgili adım güvenli biçimde atlanır ve raporda nedeni yazar.
**YouTube'a yükleme varsayılan olarak KAPALIDIR**: aşağıdaki 3 secret eklenip `YOUTUBE_YAYIN` değişkeni `1` yapılmadıkça
hiçbir video yüklenmez.

Yer: GitHub → depo → **Settings → Secrets and variables → Actions**.

## Secrets

| Ad | Ne için | Yoksa |
|---|---|---|
| `GEMINI_API_KEY` | senaryo, AI sahne görseli, Veo klip, SEO meta, çeviri (mevcut) | üretim yapılmaz (kod 2) |
| `YOUTUBE_CLIENT_ID` | YouTube OAuth2 istemcisi | yükleme atlanır |
| `YOUTUBE_CLIENT_SECRET` | YouTube OAuth2 istemci sırrı | yükleme atlanır |
| `YOUTUBE_REFRESH_TOKEN` | kanal sahibinin yenileme jetonu | yükleme atlanır |
| `GOOGLE_TTS_API_KEY` | uzun belgeselde Chirp 3 HD ses (`tr-TR-Chirp3-HD-Charon`) | Edge-TTS (`tr-TR-AhmetNeural`) |
| `ELEVENLABS_API_KEY` | uzun belgeselde ElevenLabs sesi (önceliklidir) | Chirp 3 HD → Edge |

## Variables (Variables sekmesi)

| Ad | Değer | Anlamı |
|---|---|---|
| `YOUTUBE_YAYIN` | `1` | **yükleme anahtarı**; başka her değer = yükleme yok |
| `ELEVENLABS_VOICE_ID` | ses kimliği | ElevenLabs kullanılacaksa zorunlu |

## YouTube OAuth2 refresh token alma (bir kez)

1. Google Cloud Console → yeni proje → **YouTube Data API v3** ve **YouTube Analytics API**'yi etkinleştir.
2. OAuth onay ekranı: *External*, kendi hesabını *Test user* olarak ekle. Kapsamlar:
   `https://www.googleapis.com/auth/youtube.upload`, `https://www.googleapis.com/auth/youtube.force-ssl` (ilk yorum,
   kapak), `https://www.googleapis.com/auth/yt-analytics.readonly` (analitik).
3. Credentials → **OAuth client ID** → *Desktop app* → Client ID ve Client secret'ı kopyala.
4. Kendi bilgisayarında (bir kez) yenileme jetonu al, örneğin `google-auth-oauthlib` ile:
   ```python
   from google_auth_oauthlib.flow import InstalledAppFlow
   f = InstalledAppFlow.from_client_config({"installed": {"client_id": "...", "client_secret": "...",
       "auth_uri": "https://accounts.google.com/o/oauth2/auth", "token_uri": "https://oauth2.googleapis.com/token"}},
       scopes=["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.force-ssl",
               "https://www.googleapis.com/auth/yt-analytics.readonly"])
   print(f.run_local_server(port=0, access_type="offline", prompt="consent").refresh_token)
   ```
5. Çıkan değeri `YOUTUBE_REFRESH_TOKEN` olarak kaydet. Not: OAuth uygulaması *Testing* durumundaysa Google yenileme
   jetonunu 7 günde geçersiz kılar; kalıcı kullanım için onay ekranını *In production* yap.
6. Özel kapak (thumbnail) yüklemek için kanalın telefonla doğrulanmış olması gerekir; değilse kapak adımı uyarı verir,
   video yine yüklenir.

## Kuyruk

- `yayin_takvimi.yaml`'ı düzenle (konu, mod, `yayin_tarihi_saati`, `diller`). Denetim:
  `python3 -m motor.studyo.kuyruk_yoneticisi denetle`.
- Durum (`bekliyor` → `uretilen` → `yuklendi` | `hata`) bot tarafından **`yayin-durumu` dalındaki** `yayin/durum.json`
  dosyasına yazılır; main'e otomatik commit yapılmaz. Bir görevi yeniden üretmek için o dosyadan girdisini silin.
- `Otonom yayın` iş akışı her gün 08:23'te (TR) çalışır; yayın saati 30 saat içinde olan ilk görevi "Belgesel üret"
  ile ürettirir; üretim bitince `Yayın yükle` (workflow_run) videoyu
  gelecekteki yayın saati için **zamanlanmış (private + publishAt)** olarak yükler.

## Maliyet notu

`ai_klip` (Veo görselden video) varsayılan açıktır ama sınırlıdır: Shorts başına 1, uzun belgesel başına en çok 3 klip
(4 sn). Kapatmak için "Belgesel üret" girdisi `ai_klip: false`. Chirp 3 HD / ElevenLabs yalnız uzun belgeselde kullanılır.
