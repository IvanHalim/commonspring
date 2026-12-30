# Spesifikasi Kebutuhan Perangkat Lunak

Commonspring v0.6, 30 Desember 2026

[English](Commonspring_v0.6_Software_Requirements_Specification.md). [Versi Word Bahasa Indonesia](Commonspring_v0.6_Software_Requirements_Specification.id.docx).

## 1  Gambaran umum produk

Commonspring adalah perusahaan yang berpusat pada manusia, dengan dukungan teknologi. Commonspring membantu orang membangun komunitas yang saling mendukung. Fokus saat ini adalah bantuan keuangan bersama dalam kelompok privat. Anggota menyepakati terlebih dahulu cara menggunakan uang yang mereka sisihkan dan jumlah yang dapat dikomitmenkan masing-masing. Mereka dapat melihat dana yang belum terpakai dan tetap menjadi milik mereka saat periode perjanjian berakhir.

[Visi dan prinsip](../VISION.id.md) mengeksplorasi cara orang juga dapat berbagi waktu, keterampilan, dan barang. Gagasan seperti pendampingan terorganisasi dan peminjaman peralatan berada di luar cakupan rilis ini. Proyek perlu menetapkan spesifikasi dan menyetujui setiap usulan sebelum menjadikannya bagian dari produk.

### Manusia dan teknologi

Commonspring berinvestasi pada karyawan dan rekan kolaborasi yang membangun serta mendukungnya. Pertimbangan manusia, kreativitas, dan kolaborasi merupakan unsur utama perusahaan. [Komitmen untuk berinvestasi pada orang-orang di dalam perusahaan](../VISION.id.md#berinvestasi-pada-orang-orang-di-dalam-perusahaan) menjelaskan kepercayaan, tanggung jawab, dukungan, dan kesempatan berkembang yang ingin kami berikan melalui tanggung jawab yang bermakna atas pekerjaan, pembelajaran, dan pendampingan.

Teknologi perlu mendukung kemampuan manusia dan mengurangi pekerjaan rutin. Perangkat lunak harus mempertahankan verifikasi, pemungutan suara, dan persetujuan pembayaran oleh manusia sebagaimana ditetapkan dalam REQ-02, VOT-03, dan PAY-02, serta penetapan temuan oleh manusia yang independen dan mekanisme banding dalam DUE-04 dan GOV-02. Perhitungan, batas, dan tenggat otomatis tetap mengikuti perjanjian yang telah diterima.

Fitur kecerdasan buatan (AI) dan model bahasa besar (LLM) berada di luar cakupan v0.6. Setiap usulan pada masa depan memerlukan spesifikasi serta persetujuan tersendiri. Usulan tersebut harus memastikan rekomendasi AI hanya bersifat saran, mencegah keluaran model menggantikan persetujuan manusia yang diwajibkan atau penetapan temuan yang berdampak merugikan, serta mempertahankan akses terhadap peninjauan manusia dan banding.

### Permasalahan

Anggota dapat langsung keluar setelah menerima bantuan. Kelompok harus menentukan jumlah bantuan yang mampu diberikan meskipun anggota tersebut tidak pernah berkontribusi lagi. Persetujuan, transfer, dan setoran yang terlewat masing-masing memerlukan bukti tersendiri.

### Pengguna dan tujuan

**Anggota dan pemohon.** Anggota memilih jumlah yang akan dikomitmenkan. Pemohon menyatakan jumlah bantuan yang berguna bagi mereka dan dapat melihat apakah kelompok mampu menyediakannya.

**Pengurus dan penelaah independen.** Pengurus memverifikasi permohonan dan mengesahkan pembayaran. Penelaah menyelidiki kesalahan atau penyalahgunaan tanpa mengungkapkan perkara kepada kelompok.

**Operator dan kustodian pemulihan.** Operator mencocokkan pembayaran dengan catatan dan menghentikan sementara aktivitas ketika bukti belum tersedia. Kustodian membantu memulihkan akses dengan pengendalian yang independen.

### Gambaran keberhasilan

Lima anggota masing-masing menyetor Rp100.000 selama tiga bulan. Salah satunya meminta Rp400.000 dan bersedia menerima Rp100.000. Tingkat pertama penerima mengizinkan Rp100.000. Dengan batas eksposur yang mencukupi, masing-masing dari empat pemberi dana menyisihkan Rp25.000. Kekurangan pendanaannya adalah Rp300.000.

Jika penerima keluar setelah penyelesaian pembayaran, hibah tetap berlaku. Dana miliknya sendiri sebesar Rp300.000 tetap menjadi miliknya. Jika ia tidak dapat dihubungi sebelum memberikan konfirmasi, lepaskan penawaran yang belum dibayar saat masa berlakunya habis. Pembayaran yang statusnya belum pasti harus direkonsiliasi terlebih dahulu.

### Cakupan spesifikasi

Kebijakan 6 hanya berlaku setelah diterima secara eksplisit. Perintah pembayaran dan pemungutan suara yang sudah ada berdasarkan kebijakan 5 tetap mengikuti aturan semula. Antarmuka peramban, proses latar belakang (worker), dan penyedia yang tidak terhubung menggunakan peserta, laporan transaksi, pesan, dan uang fiktif.

Kebutuhan bernomor menetapkan perilaku yang diharapkan. Nilai bawaan berlaku kecuali perjanjian yang diterima menetapkan alternatif. Bagian 10 mencantumkan pemeriksaan penerimaan dan pengujian pendukung.

**Referensi**  [IMPLEMENTATION_REPORT.md](../IMPLEMENTATION_REPORT.md), [docs/TERMS.md](TERMS.md)

## 2  Keanggotaan kelompok dan perjanjian

Kelompok (circle) hanya dapat diikuti melalui undangan. Periode perjanjian (term) merupakan kontrak dengan tanggal tertentu di dalam sebuah kelompok. Anggota dapat memiliki komitmen terpisah di beberapa kelompok.

### Wewenang masing-masing peran

| Peran | Tindakan yang diizinkan | Batas wewenang |
| --- | --- | --- |
| Anggota | Menerima ketentuan, mengomitmenkan dana, memberikan suara jika memenuhi syarat, dan menawarkan pemberian sukarela. | Hanya dapat mengarahkan penggunaan saldo bebas miliknya sendiri. |
| Pemohon | Menyerahkan bukti, menetapkan jumlah minimum, dan mengonfirmasi pembayaran. | Tidak dapat memverifikasi, memberikan suara, menggunakan hak pengecualian kontribusi, atau menandatangani hibahnya sendiri. |
| Pengurus | Mengundang anggota, mengusulkan ketentuan, memverifikasi permohonan, dan menandatangani perintah pembayaran. | Verifikator dan penerima tidak dapat menandatangani pembayaran yang sama. |
| Penelaah perkara | Memeriksa bukti yang ditugaskan, mencatat penahanan, atau menetapkan tindakan perbaikan. | Menggunakan penunjukan pihak luar dengan lingkup terbatas dan penelaah banding yang terpisah. |
| Operator | Merekonsiliasi laporan transaksi, memeriksa kondisi sistem, menghentikan sementara aktivitas, dan meninjau kelanjutannya. | Akses operator saja tidak memberikan wewenang untuk membelanjakan dana. |
| Kustodian pemulihan | Memeriksa identitas dan menerbitkan satu fragmen pemulihan. | Satu kustodian tidak dapat memulihkan akun sendirian. |

### Persetujuan dan partisipasi

**CIR-01  Penerimaan anggota.** Tampilkan piagam kelompok sebelum orang bergabung. Wajibkan undangan yang sah dan penerimaan secara eksplisit. Pisahkan keanggotaan kelompok dari keikutsertaan dalam periode perjanjian keuangan.

**CIR-02  Penawaran.** Publikasikan tanggal, daftar peserta, pembagian dana, jadwal setoran, cadangan, pemungutan suara, porsi yang sama besar, hak pengecualian kontribusi (opt-out), tingkat penerima, serta aturan keadaan darurat dan keluar. Tampilkan batas dalam IDR dan tanggal yang dapat dipenuhi sebelum persetujuan diberikan.

**CIR-03  Aktivasi.** Wajibkan setidaknya tiga anggota aktif, tanda tangan seluruh peserta atas salinan ketentuan yang sama, batas eksposur yang telah diterima, dan ketersediaan penelaahan independen. Perubahan daftar peserta membatalkan penawaran. Izinkan satu periode perjanjian aktif per kelompok.

**CIR-04  Tanggal dan perpanjangan.** Izinkan tanggal mulai saat aktivasi atau tanggal mulai terjadwal, dengan tanggal akhir dalam lima tahun kalender sejak penyusunan draf. Batasi peninjauan usulan hingga tujuh hari atau tenggat aktivasi jika lebih awal. Wajibkan persetujuan dan komitmen baru untuk periode baru.

**CIR-05  Partisipasi kemudian.** Wajibkan persetujuan terpisah untuk keikutsertaan yang terlambat. Pertahankan daftar peserta sebelumnya. Penghentian sementara pendanaan yang telah ditinjau hanya memengaruhi pembebanan porsi. Penyesuaian setoran hanya memengaruhi kewajiban yang ditentukan.

**Referensi**  [docs/TERMS.md](TERMS.md), [docs/PERMISSIONS.md](PERMISSIONS.md)

## 3  Kepemilikan, komitmen, dan saldo

Saldo bebas adalah uang yang dapat digunakan oleh pemiliknya. Komitmen memberi kelompok wewenang untuk membebankan suatu porsi berdasarkan aturan yang telah diterima. Penyisihan mencadangkan sebagian saldo yang sudah ada untuk permohonan tertentu. Semua jumlah menggunakan satuan rupiah Indonesia (IDR) bulat.

### Alokasi setoran

**BAL-01  Konfirmasi.** Tampilkan penerimaan yang masih tertunda secara terpisah. Kreditkan hanya pokok yang telah dikonfirmasi setelah dikurangi biaya penerimaan dana yang didukung bukti. Tampilkan jumlah bruto, biaya, jumlah neto, dan alokasi. Pengisian saldo dompet harus membuat seluruh jumlah neto tetap bebas digunakan.

**BAL-02  Setoran perjanjian.** Identifikasi kelompok, versi kontrak, dan alokasi yang tepat sebelum konfirmasi. Terapkan pembagian yang telah diterima pada jumlah neto. Bulatkan bagian pribadi ke bawah ke rupiah bulat dan komitmenkan sisanya atas nama pemilik yang sama.

| Contoh perjanjian | Setoran neto | Saldo bebas | Saldo terkomitmen |
| --- | ---: | ---: | ---: |
| Bersama | Rp100.000 | Rp0 | Rp100.000 |
| Pribadi | Rp100.000 | Rp100.000 | Rp0 |
| Hibrida, 80% pribadi | Rp100.001 | Rp80.000 | Rp20.001 |

**BAL-03  Komitmen eksplisit.** Izinkan pemilik yang memenuhi syarat mengomitmenkan dana bebas ke periode bersama atau hibrida yang aktif. Gunakan terlebih dahulu dana bebas dari periode tersebut, lalu dana lain yang memenuhi syarat milik orang yang sama, diurutkan berdasarkan tanggal akhir periode paling awal dan ID yang stabil. Tolak jika dana tidak mencukupi.

### Informasi yang wajib ditampilkan pada layar saldo

**BAL-04  Tampilan anggota.** Tampilkan total milik anggota, saldo bebas, komitmen per kontrak, penyisihan, jumlah yang sedang diproses, dan pelepasan dana. Jelaskan jumlah mana yang sudah termasuk dalam jumlah lainnya. Jangan pernah menambahkan dana yang ditahan ke saldo pemilik untuk kedua kalinya.

**BAL-05  Tampilan kelompok.** Kurangi hibah yang masih menjadi kewajiban, komitmen yang tidak tersedia, dan cadangan terlindungi sebelum pengeluaran baru. Ungkapkan hanya angka agregat dan angka milik pengguna yang sedang melihat.

**BAL-06  Kekekalan dana.** Hubungkan setiap entri pada jurnal yang hanya dapat ditambahi dengan pemilik, periode, dan sumbernya. Komitmen dan pelepasan komitmen tidak mengubah kas. Seimbangkan pasangan transfer. Jalankan perintah tulis secara berurutan untuk mencegah pembelanjaan ganda. Kembalikan hasil semula untuk percobaan ulang yang identik dan tolak penggunaan ulang referensi anggota yang isinya bertentangan.

### Batas dengan dana awal pendirian

**BAL-07  Pemberian awal.** Tandai kontribusi ke dana awal pendirian yang terpisah sebagai pemberian komunal. Pisahkan buku besar, aturan pemungutan suara, dan permohonan bantuannya. Peningkatan versi maupun perpanjangan tidak boleh mengubah donasi lama menjadi hak tagih individu.

**Referensi**  [docs/MONEY.md](MONEY.md), [docs/SPECIFICATION.md](SPECIFICATION.md)

## 4  Permohonan, verifikasi, dan pemungutan suara

### Membuka permohonan

**REQ-01  Pengajuan.** Kumpulkan kategori, bulan pengeluaran, ringkasan publik, bukti privat, target, jumlah minimum yang berguna, sumber pendanaan, dan tenggat. Wajibkan jumlah minimum positif yang tidak melebihi target. Jumlah minimum yang lebih rendah mengizinkan pembayaran sebagian.

**REQ-02  Verifikasi.** Untuk bantuan kolektif, periksa penerima dan sisihkan dana dari semua sumber saat verifikasi independen. Permohonan yang didanai sendiri atau hanya melalui pemberian sukarela memerlukan peninjauan bukti tanpa pemungutan suara kolektif.

**REQ-03  Pengeluaran terkait.** Izinkan satu permohonan bantuan komunitas aktif per pemohon, periode, kategori, dan bulan pengeluaran. Hubungkan revisi, cegah pembayaran ganda, dan izinkan keberatan secara privat. Perubahan material memerlukan usulan dan persetujuan baru.

**REQ-04  Frekuensi.** Jika aturan ini dipilih, batasi pengajuan biasa hingga dua per pemohon per kelompok dalam rentang 30 hari berjalan. Kecualikan permohonan yang sepenuhnya didanai sendiri dan pengaduan. Permohonan mendesak dapat melewati batas ini, tetapi tetap memerlukan verifikasi.

**REQ-05  Sumber.** Izinkan komponen kolektif yang lebih kecil dari total dalam periode bersama dan hibrida. Periode pribadi melarang hibah. Batasi jumlah hibah ditambah dana sendiri agar tidak melebihi target. Pemberian sukarela terpisah yang telah disahkan dapat menutup kekurangan.

### Tenggat hibah kolektif yang dipublikasikan

**VOT-01  Pembukaan.** Bekukan daftar pemberi dana dan daftar pemilih secara terpisah saat verifikasi. Kecualikan pemohon dari keduanya dan pihak dengan konflik kepentingan substantif dari pemberian otorisasi. Wajibkan daftar pemilih yang tidak kosong. Publikasikan porsi, jumlah minimum, biaya, dan tenggat.

| Prosedur bawaan | Durasi pemungutan suara | Waktu tambahan untuk menggunakan hak pengecualian kontribusi |
| --- | ---: | ---: |
| Hibah biasa | 7 hari | 48 jam |
| Hibah besar pada atau di atas ambang yang disepakati | 14 hari | 48 jam |
| Keadaan mendesak yang terverifikasi dengan otorisasi sebelumnya | 48 jam | 12 jam |

**VOT-02  Pengaturan waktu.** Terapkan ambang hibah besar pada bagian hibah. Sisakan setidaknya satu jam untuk pendanaan dan persetujuan setelah batas waktu pengecualian kontribusi berakhir. Pastikan seluruh tenggat berada dalam periode perjanjian. Periksa waktu server pada setiap tindakan. Jangan pernah menutup pemungutan suara lebih awal.

**VOT-03  Suara.** Izinkan setiap pemilih memberikan satu suara ya, tidak, atau abstain yang dapat direvisi hingga penutupan. Bedakan respons yang belum diberikan. Anggota yang keluar atau ditangguhkan tidak boleh mengurangi daftar pemilih semula untuk keperluan kuorum.

**VOT-04  Keputusan.** Wajibkan setidaknya satu suara ya dan dukungan tiga perempat dari seluruh daftar pemilih yang dibekukan, dibulatkan ke atas. Suara tidak sah tidak boleh dihitung atau mengurangi penyebut. Penolakan memulai masa tunggu untuk pengeluaran yang sama. Pertahankan pemungutan suara dana awal pendirian dan pengurus.

**Referensi**  [docs/USER_GUIDE.md](USER_GUIDE.md), [commonspring/support.py](../commonspring/support.py)

## 5  Pembebanan porsi, pengecualian, dan pendanaan

### Wewenang yang dapat diberikan melalui pemungutan suara

**SHR-01  Porsi yang sama besar.** Kecualikan pemohon secara otomatis. Sertakan setiap pemberi dana aktif lainnya yang memenuhi syarat, termasuk yang kapasitasnya nol. Hentikan pembebanan baru saat keluar, penghentian sementara pendanaan disetujui, atau partisipasi dibatasi. Penghentian sementara saja tidak pernah membatalkan hak suara.

**SHR-02  Kekurangan dana.** Bagi jumlah permohonan kolektif, dana bersama yang tersedia, dan sisa batas penerima secara terpisah dengan jumlah pemberi dana. Bulatkan ke bawah. Ambil nilai terkecil di antara hasil tersebut dan seluruh kapasitas individu. Jika hasilnya nol atau tidak ada pemberi dana, jelaskan kekurangannya. Jika tidak, sisihkan jumlah yang sama per pemilik secara atomik. Jangan pernah menaikkan porsi yang telah ditetapkan.

**SHR-03  Pilihan pribadi.** Berikan satu hak pengecualian kontribusi per periode kepada setiap peserta bersama atau hibrida. Periode pribadi tidak memilikinya. Wajibkan porsi positif yang sudah disisihkan, partisipasi yang masih berlaku, dan autentikasi multifaktor (MFA) yang baru dilakukan. Kecualikan pemohon. Izinkan penggunaan hak tersebut sejak pemungutan suara dibuka hingga tepat sebelum tenggat yang dipublikasikan, apa pun pilihan suaranya.

| Status hak pengecualian | Perilaku yang diwajibkan |
| --- | --- |
| Tersedia | Pemegang dapat mengecualikan satu porsi yang memenuhi syarat. Hak ini tidak perlu diperoleh melalui aktivitas, tidak dapat dipindahtangankan, dan tidak dibawa ke periode berikutnya. |
| Dicadangkan | Lepaskan hanya porsi orang tersebut kembali ke periode perjanjian. Tolak penggunaan kedua pada permohonan yang berbeda. Pertahankan pencadangan hak selama status pembayaran belum pasti. |
| Terpakai | Penyelesaian pembayaran dengan anggota tersebut dikecualikan menghabiskan haknya. Pengembalian pembayaran kemudian tidak memulihkan hak tersebut. |
| Kedaluwarsa | Hak yang belum digunakan berakhir saat kontrak berakhir atau keluar dari partisipasi keuangan disetujui. Bergabung kembali tidak dapat mengatur ulang hak itu. |

**SHR-04  Hasil tanpa pembayaran.** Lepaskan pencadangan hak setelah penolakan, pembatalan, atau kegagalan pendanaan yang sudah pasti. Pulihkan status tersedia hanya jika partisipasi keuangan semula masih berlaku. Jika tidak, jadikan hak tersebut kedaluwarsa.

### Menutup kekurangan pendanaan

**SHR-05  Pemberian sukarela.** Izinkan peserta lain menjanjikan pemberian dari dana bebas dalam periode yang dipilih. Terima penggantian janji hanya jika dananya mencukupi dan tetap dalam batas target. Nilai nol menarik janji pemberian sebelum finalisasi. Jangan mengubah bobot suara maupun porsi wajib.

**SHR-06  Jumlah minimum.** Tampilkan porsi dana sendiri milik pemohon, bantuan neto dari pihak lain, total dana yang tersedia, dan kekurangannya. Cegah pembayaran di bawah jumlah minimum yang diterima. Setelah pemungutan suara gagal, lepaskan porsi kolektif. Pendanaan terpisah hanya boleh berlanjut jika bagian awal selain hibah dapat memenuhi jumlah minimum. Lepaskan dana yang belum diajukan untuk pembayaran ketika masa berlakunya habis.

**Referensi**  [docs/MONEY.md](MONEY.md), [tests/test_collective.py](../tests/test_collective.py)

## 6  Pembayaran, penyelesaian, dan pelepasan dana

### Pengesahan dan pencatatan pembayaran

**PAY-01  Konfirmasi.** Terbitkan penawaran kolektif yang dapat dibayar setelah seluruh jendela waktu berakhir. Wajibkan persetujuan terautentikasi dari penerima atas rencana yang tepat sebelum 72 jam berlalu atau masa berlaku habis, mana yang lebih awal. Perubahan sumber atau tujuan memerlukan persetujuan baru tanpa memperpanjang waktu.

**PAY-02  Tanda tangan.** Sisihkan biaya yang ditanggung sponsor. Wajibkan dua tanda tangan berbeda yang memenuhi syarat, selain verifikator, penerima, dan pihak yang memiliki konflik kepentingan. Ikat persetujuan pada perjanjian, akun, permohonan, jumlah, sumber, tujuan, dan biaya. Periksa kembali persetujuan, kelayakan, dan penahanan saat pengiriman.

**PAY-03  Simulasi.** Pada tanda tangan sah kedua, debit sumber yang tepat satu kali. Penawaran kolektif menentukan tujuan bank uji. Jika didukung, pengiriman ke dompet mengkreditkan saldo bebas penerima.

**PAY-04  Pengujian penyedia.** Catat setiap instruksi sumber sebelum mengirimkannya. Amankan semua sumber sebelum mengirim pembayaran. Jika respons hilang, pertahankan penahanan yang terdampak dan telusuri referensi semula. Jangan pernah mengirim ulang hanya karena batas waktu respons terlampaui. Wajibkan kecocokan status penyedia, pengambilan dana dari sumber, dan laporan transaksi yang telah diselesaikan sebelum membukukan debit.

**PAY-05  Biaya dan pengembalian.** Bebankan biaya pembayaran dan pajak yang didukung bukti kepada sponsor yang didanai secara terpisah. Sisihkan dana untuk tagihan tertunda sampai terselesaikan. Wajibkan bukti penyelesaian dan dua persetujuan untuk pengembalian. Pulihkan jumlah milik pemilik semula, secara proporsional untuk pengembalian sebagian. Kreditkan pengembalian setelah masa berlaku habis ke saldo bebas.

### Ketika anggota keluar

**END-01  Keluar.** Hentikan eksposur baru saat permohonan keluar diajukan. Selesaikan penutupan dalam 14 hari. Percepat peninjauan terkait keselamatan, kesulitan, atau pelanggaran dalam 72 jam. Lepaskan hanya porsi yang masih tentatif. Batalkan hibah penerima yang keluar jika dapat dipastikan belum dikirim. Pertahankan sumber yang statusnya belum terselesaikan.

**END-02  Berakhirnya masa berlaku.** Pada penutupan, lepaskan dana yang belum terpakai berdasarkan pemiliknya. Pembayaran yang belum pasti hanya menahan jumlah yang terdampak. Hibah yang telah dibayar tidak menimbulkan utang. Tampilkan kewajiban yang masih ditahan, tenggat, dan mekanisme banding.

**END-03  Penarikan.** Tarik uang bebas ke tujuan yang telah diverifikasi. Wajibkan dua tanda tangan. Jika pengurus tidak tersedia, gunakan dua pemberi otorisasi penyelesaian dengan lingkup terbatas. Pastikan hak tagih yang tidak aktif tetap dapat dipulihkan. Perintah yang belum dikirim kedaluwarsa dalam 72 jam.

**Referensi**  [docs/MONEY.md](MONEY.md), [docs/TERMS.md](TERMS.md), [tests/test_finance_v5.py](../tests/test_finance_v5.py)

## 7  Akses, privasi, dan penyelesaian perselisihan

### Perlindungan akun

**SEC-01  Sesi.** Tolak permintaan perubahan tanpa otorisasi dan permintaan perubahan dari origin berbeda (cross-origin). Periksa sesi dan token permintaan pada operasi tulis yang terautentikasi. Periksa kembali sesi setelah memperoleh kunci tulis basis data. Wajibkan pemeriksaan multifaktor dalam lima menit terakhir untuk tindakan sensitif, termasuk janji pemberian, pengecualian, dan tanda tangan. Setelah autentikasi ulang, minta pengguna mengonfirmasi kembali tindakan tersebut.

**SEC-02  Autentikator hilang.** Terima kata sandi yang sudah ada dan kode pemulihan yang belum digunakan. Jika kode juga hilang, wajibkan dua kustodian berbeda mencatat pemeriksaan identitas yang terpisah dalam rentang 30 menit. Masing-masing menyerahkan satu fragmen privat. Wajibkan kedua fragmen dan kata sandi yang sudah ada dalam sepuluh menit setelah pemeriksaan kedua.

**SEC-03  Pencabutan.** Setelah peninjauan pemulihan selesai, nonaktifkan faktor lama dan batalkan sesi, kode, serta otorisasi tertunda yang sudah ada. Wajibkan pendaftaran ulang autentikator sebelum tindakan sensitif. Kustodian tidak dapat mengatur ulang kata sandi anggota.

### Informasi yang boleh dilihat

**SEC-04  Privasi.** Tampilkan saldo, suara, dan pengecualian milik anggota sendiri bersama total kelompok. Batasi bukti privat, informasi pemulihan, dan unduhan perkara hanya untuk pengguna yang berwenang. Lindungi bidang sensitif baru dengan enkripsi terautentikasi. Jangan masukkan narasi privat dan rincian bank ke pemberitahuan, URL, atau log. Batasi ekspor pada data yang diizinkan bagi peran pemohon ekspor.

Kelompok kecil dapat menyimpulkan pilihan orang dari angka total. Catatan lama dan metadata dapat tetap terlihat oleh administrator hos. Peserta dapat menyimpan salinan hasil ekspor. Seluruh simulasi harus menggunakan informasi fiktif.

### Tata kelola dan tindakan perbaikan

**GOV-01  Penunjukan.** Izinkan anggota aktif yang telah menerima piagam menominasikan anggota lain untuk perubahan pengurus. Berikan pemberitahuan satu hari sebelumnya dan waktu pemungutan suara tiga hari. Wajibkan setidaknya dua suara ya serta dukungan minimal dua pertiga dari daftar awal peserta yang memenuhi syarat. Blokir pengeluaran jika penandatangan yang memenuhi syarat berjumlah kurang dari dua.

**GOV-02  Keberatan privat.** Izinkan peserta saat ini dan mantan peserta melaporkan kesalahan atau penyalahgunaan, menyerahkan bukti privat, dan memantau perkara mereka sendiri. Tunjuk penelaah independen. Catat konflik kepentingan, temuan, tindakan perbaikan, dan akses terhadap bukti. Wajibkan persetujuan terpisah untuk setiap usulan eskalasi ke pihak luar.

**GOV-03  Peninjauan.** Pilah bukti baru berdasarkan kebutuhan penanganannya. Catat akses perkara dan penahanan yang memiliki batas waktu. Targetkan empat jam untuk penyalahgunaan mendesak, dua hari kerja untuk kasus lain, dan tujuh hari untuk keputusan. Wewenang yang belum digunakan untuk mengirim pembayaran dan masih belum terselesaikan dibatasi hingga 14 hari sejak hambatan internal paling awal. Pertahankan mekanisme banding.

**Referensi**  [docs/PERMISSIONS.md](PERMISSIONS.md), [docs/SECURITY_AND_LIMITATIONS.md](SECURITY_AND_LIMITATIONS.md), [docs/INCIDENTS.md](INCIDENTS.md)

## 8  Antarmuka dan batas operasional

### Aplikasi dan worker

**OPS-01  Antarmuka anggota.** Dukung navigasi papan ketik dan alur perjanjian pada lebar 320 piksel. Tampilkan kelompok, periode, jumlah rupiah, zona waktu, dan tenggat. Jelaskan cara memperbaiki kesalahan tanpa menampilkan ulang masukan privat.

**OPS-02  Layanan.** Validasi permintaan JSON dengan batas yang ditetapkan. Jalankan operasi tulis secara berurutan pada satu basis data utama SQLite. Terapkan aturan akun, otorisasi, saldo, dan tenggat yang sama pada aplikasi dan worker. Pisahkan data demo dari akun yang sudah ada.

**OPS-03  Pemberitahuan.** Buat pengingat privat di dalam aplikasi melalui antrean persisten. Lacak pembuatan, percobaan, dan simulasi pengiriman secara terpisah. Hentikan setelah lima percobaan gagal dan tampilkan kegagalan kepada operator. Pengingat yang belum dibaca atau gagal dikirim tidak dapat memperpanjang pemungutan suara.

**OPS-04  Pemantauan.** Tampilkan perkara yang melewati tenggat, penahanan, dan pemberitahuan gagal. Tandai jika laporan keaktifan worker tidak ada atau sudah lebih dari 120 detik. Tampilkan kapasitas yang tersisa secara terpisah.

**OPS-05  Penghentian darurat.** Hentikan sementara pengeluaran baru atas permintaan operator atau ketika bukti sudah tidak mutakhir, tidak lengkap, atau tidak konsisten. Tetap kumpulkan bukti. Dalam mode penyedia, wajibkan peninjauan oleh operator independen dan perbandingan terbaru yang cocok sebelum melanjutkan.

### Batas untuk latihan satu kelompok

**OPS-06  Eksposur.** Terapkan seluruh batas di bawah secara bersamaan dengan konfigurasi sintetis tetap. Di dalam setiap transaksi, tolak operasi apa pun yang melampaui batas.

| Ukuran | Maksimum |
| --- | ---: |
| Peserta dalam satu perjanjian bersama dengan tanggal tetap | 10 |
| Komitmen per anggota | Rp100.000 |
| Porsi wajib per anggota per permohonan, sebelum pemeriksaan saldo | Rp20.000 |
| Permohonan atau pembayaran | Rp200.000 |
| Total dana anggota, termasuk penerimaan tertunda | Rp1.200.000 |
| Aktivitas pengeluaran kumulatif, termasuk jumlah yang ditahan dan dibalik | Rp1.500.000 |

Dengan sembilan pemberi dana, batas uji coba per orang membatasi bagian kolektif hingga Rp180.000 meskipun jumlah permohonan lebih besar. Penyelesaian hak pemilik memiliki pengendalian tersendiri.

**OPS-07  Perbandingan.** Pertahankan 15 perbandingan model historis. Jalankan ulang kasus lima anggota dengan dan tanpa batas penerima. Laporkan eksposur, kebutuhan yang belum terpenuhi, keterlambatan, dan rujukan. Hibah yang diblokir bukan bukti penipuan.

**Referensi**  [docs/PILOT.md](PILOT.md), [commonspring/limits.py](../commonspring/limits.py), [docs/SCENARIOS.md](SCENARIOS.md), [tests/test_simulation.py](../tests/test_simulation.py)

## 9  Migrasi, pemulihan, dan syarat rilis

### Peningkatan versi perjanjian sebelumnya

**MIG-01  Pemeriksaan awal.** Periksa basis data sebelumnya sebelum mengubahnya dan sekali lagi di bawah kunci tulis. Blokir peningkatan dari versi 4 jika ada periode berstatus draf, diusulkan, siap, atau aktif; saldo pribadi yang belum diselesaikan; transfer atau permohonan tertunda; penahanan aktif; pembayaran yang belum pasti; atau tindakan perbaikan yang belum selesai dan bergantung pada aturan lama. Selesaikan penutupan berdasarkan wewenang semula terlebih dahulu.

**MIG-02  Catatan historis.** Pertahankan perjanjian, donasi, suara, pembayaran tertunda, tanggal, pemberian, dan kepemilikan sebelumnya secara utuh. Jangan pernah menyimpulkan adanya persetujuan, insiden, atau syarat baru tanpa dasar eksplisit. Verifikasi pengikatan akun dan kunci asing. Batalkan seluruh perubahan jika terjadi kegagalan.

### Pemulihan instalasi terlindungi

**REC-01  Titik pemulihan.** Gunakan kunci enkripsi terpisah untuk bidang privat dan data pemulihan. Dalam mode terlindungi, simpan titik pemulihan lengkap yang terenkripsi untuk setiap transaksi aplikasi yang membuat perubahan. Nyatakan keberhasilan hanya setelah commit dan penyimpanan persisten tanda terima yang cocok. Tolak snapshot teks biasa maupun titik pemulihan yang lebih besar dari 128 MiB.

**REC-02  Rekonstruksi.** Isolasi proses penulis semula. Periksa cadangan, setiap tanda terima yang terhubung, riwayat asal-usul basis data, dan sidik jari tanda terima terbaru yang disimpan secara independen. Tolak celah, perubahan, atau ketidakcocokan. Batalkan sesi dan pertahankan status jeda pada salinan hasil rekonstruksi. Snapshot saja harus membuat aktivitas perjanjian tetap dinonaktifkan.

**REC-03  Melanjutkan operasi.** Bandingkan total pemilik, penahanan, dana sponsor, dan setiap instruksi yang belum selesai dengan bukti yang tersedia. Selesaikan ketidaksesuaian. Wajibkan dua operator berbeda dengan MFA yang baru dilakukan untuk meninjau dalam satu jam. Pertahankan penahanan darurat dan kelompok yang tidak terkait.

Target pemulihan yang diusulkan adalah tidak ada perubahan yang telah diakui yang hilang sampai titik yang telah disaksikan, serta tersedianya salinan terverifikasi dalam status jeda dalam empat jam. Demo sekali pakai tidak memiliki jaminan tersebut.

### Syarat penggunaan dana nyata pada masa depan

Rilis ini terbatas pada simulasi. Adaptor pembayaran yang ada belum memiliki kendali terverifikasi atas sumber dana individu. Uji coba dengan dana nyata memerlukan persetujuan tertulis terkait kustodi dan penyedia, identitas serta tujuan yang terverifikasi, peninjauan keamanan dan privasi independen, kebijakan retensi, pengujian pemulihan di luar hos, serta jalur eskalasi yang memiliki petugas.

Rencanakan tiga pengurus independen selain pemohon, penelaah luar utama dan cadangan, penelaah banding terpisah, serta dua pemberi otorisasi penyelesaian. Pisahkan tugas operator dan pemulihan. Keberadaan akun saja tidak dapat membuktikan independensi.

**Referensi**  [docs/MIGRATIONS.md](MIGRATIONS.md), [docs/RECOVERY.md](RECOVERY.md), [docs/READINESS.md](READINESS.md), [docs/PILOT.md](PILOT.md)

## 10  Kriteria penerimaan dan cakupan pengujian

### Keputusan hibah dengan sembilan pemilih yang memenuhi syarat

Terapkan VOT-03 dan VOT-04 pada waktu penutupan yang dijadwalkan. Tujuh dari sembilan anggota yang memenuhi syarat harus memberikan suara ya. Lima sekutu tidak dapat mengesahkan hibah dengan mengandalkan anggota yang diam.

| Ya | Tidak | Abstain | Belum merespons | Hasil yang diharapkan |
| ---: | ---: | ---: | ---: | --- |
| 5 | 0 | 0 | 4 | Tolak. Empat anggota yang diam tidak menambah suara. |
| 5 | 4 | 0 | 0 | Tolak. Ambang tetap tujuh. |
| 6 | 0 | 3 | 0 | Tolak. Abstain tidak menambah dukungan. |
| 7 | 0 | 0 | 2 | Setujui, lalu tunggu berakhirnya waktu pengecualian kontribusi. |

### Pemeriksaan penerimaan berdasarkan kelompok kebutuhan

Kolom terakhir menyebutkan modul Python di direktori tests. Periksa hasil yang terlihat maupun catatan keuangan setiap kali uang terlibat.

| Kelompok | Masukan pengujian dan hasil yang diwajibkan | Modul pengujian |
| --- | --- | --- |
| CIR, BAL | Ubah daftar peserta sebelum aktivasi. Tolak penawaran lama. Ajukan dua komitmen terhadap saldo yang sama. Cegah pembelanjaan ganda. | [test_terms](../tests/test_terms.py), [test_money](../tests/test_money.py) |
| REQ, VOT | Dengan sembilan pemilih, periksa keempat hasil di atas. | [test_fair_v6](../tests/test_fair_v6.py) |
| SHR, PAY | Empat pemberi dana masing-masing menyisihkan Rp25.000. Satu keluar sebelum finalisasi. Konfirmasikan kembali Rp75.000 atau batalkan jika di bawah jumlah minimum. | [test_fair_v6](../tests/test_fair_v6.py) |
| SHR, END | Setelah penyelesaian pembayaran, kembalikan Rp300.000 setoran yang belum terpakai tanpa mengubah hibah Rp100.000. | [test_participation_v6](../tests/test_participation_v6.py) |
| SEC, GOV | Cabut akses setelah penugasan ulang. Lindungi bukti dari mantan pengurus dan anggota lain. | [test_independent_v6](../tests/test_independent_v6.py) |
| OPS, PAY | Hilangkan satu respons penyedia. Pertahankan sumber yang tepat dan periksa referensi semula tanpa pengiriman kedua. | [test_provider_v6](../tests/test_provider_v6.py) |
| OPS | Ulangi lima skenario dengan seed yang sama. Cocokkan seluruh 15 hasil dan verifikasi saldo setiap pemilik. | [test_simulation](../tests/test_simulation.py) |
| MIG, REC | Interupsi migrasi. Coba lagi dengan perintah yang telah ditandatangani, pemungutan suara aktif, dan hibah yang sudah dibayar. Pertahankan setiap sumber dan hak semula. | [test_cutover_v6](../tests/test_cutover_v6.py) |

Lihat matriks penerimaan untuk batas tambahan. Pengujian ini tidak dapat membuktikan kesiapan keuangan, hukum, atau operasional untuk penggunaan nyata.

**Referensi**  [VERIFICATION.md](../VERIFICATION.md), [tests/browser_smoke.py](../tests/browser_smoke.py), [tests/browser_terms.py](../tests/browser_terms.py), [tests/browser_finance.py](../tests/browser_finance.py)

## 11  Batas sebelum pembayaran

### Kapasitas dan batas bantuan penerima

**CAP-01  Eksposur.** Terapkan pembulatan ke bawah ke rupiah bulat terhadap batas eksposur yang diterima setiap pemilik. Batas bawaan adalah 20% per permohonan, 40% selama 30 hari, dan 100% untuk periode tersebut. Hitung seluruh porsi yang masih terbuka tanpa memandang usianya, ditambah debit terselesaikan yang berlaku setelah dikurangi pengembalian terverifikasi. Hanya pemilik yang dapat menaikkan eksposur untuk masa depan.

**CAP-02  Kelayakan.** Dengan plafon Rp400.000, bantuan biasa adalah nol sebelum tiga bulan yang memenuhi syarat, Rp100.000 pada tiga bulan, Rp200.000 pada enam bulan, dan Rp400.000 pada sembilan bulan. Kurangi seluruh bantuan kolektif yang telah diselesaikan maupun masih tertunda untuk penerima ini dalam periode tersebut, termasuk setelah perubahan tagihan atau tujuan.

**CAP-03  Bulan.** Hitung setiap bulan UTC penuh yang sudah berakhir dengan kewajiban positif setelah penyesuaian yang telah dipenuhi sepenuhnya melalui penerimaan terkonfirmasi. Alokasikan ke kewajiban tertua terlebih dahulu sampai bulan penerimaan. Kecualikan pembayaran di muka untuk bulan mendatang, pengisian saldo bebas, dan pembebasan penuh. Hitung masa partisipasi aktif hanya pada periode tanpa setoran terjadwal.

**CAP-04  Keadaan darurat.** Keputusan independen dapat mengizinkan penggunaan tingkat pertama lebih awal atau mengizinkan pertimbangan selama pembatasan. Catat alasan, jumlah maksimum, masa berlaku, lingkup, dan penelaah. Penggunaan sebelumnya tetap dihitung. Tidak ada pengecualian yang memulihkan partisipasi yang sudah ditutup atau menghapus pemeriksaan pembayaran.

### Peninjauan sebelum pengiriman

**REV-01  Pemicu.** Bekukan komitmen yang benar-benar tersedia saat pengajuan. Wajibkan peninjauan pihak luar untuk permohonan yang mencapai 10%, permohonan lain dalam 30 hari, hubungan yang material, pengecualian darurat, atau kekhawatiran berdasarkan bukti. Hubungkan revisi dan pengeluaran terkait secara privat.

**REV-02  Independensi.** Periksa konflik kepentingan pada setiap otorisasi. Tunjuk penelaah luar utama atau cadangan serta penelaah banding terpisah. Mayoritas yang sah dapat berkolusi. Jika penelaahan yang diwajibkan tidak tersedia, hentikan pengeluaran kolektif baru, sementara proses keluar dan hak tagih pribadi tetap tersedia.

**REV-03  Persetujuan.** Simpan penawaran berversi dan jawaban yang terautentikasi. Lepaskan penawaran yang ditolak atau kedaluwarsa satu kali. Konfirmasi tepat waktu tetap berlaku meskipun penerima kemudian diam, dengan tetap tunduk pada tenggat yang mendasarinya. Sebelum pengiriman, periksa kembali seluruh sumber, peran, dan persetujuan. Pertahankan referensi semula setelah proses pengiriman mengklaim instruksi tersebut.

## 12  Kewajiban yang terlewat dan hak tagih pemilik

### Keputusan independen setelah pembayaran

**DUE-01  Waktu jatuh tempo.** Gunakan pukul 00:00 UTC pada hari pertama setelah setiap bulan penuh. Batalkan kewajiban yang jatuh tempo pada atau setelah waktu keluar atau berakhirnya masa berlaku. Pastikan kewajiban sebelumnya yang belum terselesaikan tetap dapat ditinjau. Jangan pernah menyimpulkan adanya pembayaran yang terlewat dari ketidakaktifan, hasil penyedia yang belum pasti, atau penolakan untuk memberi.

**DUE-02  Linimasa.** Dari waktu jatuh tempo tertua yang belum terselesaikan, kirim pengingat privat pada hari 1 dan 7. Pada hari 14, batasi partisipasi baru dan hentikan kewajiban terjadwal berikutnya. Terbitkan pemberitahuan penutupan pada hari 30. Tutup pada hari 44. Catat setiap transisi satu kali. Izinkan kelanjutan secara eksplisit setelah koreksi sebelum penutupan.

**DUE-03  Rujukan.** Gunakan tanggal jatuh tempo pertama untuk kewajiban positif yang diwajibkan dan berada setelah penyelesaian pembayaran yang sebenarnya. Hubungkan hibah terkait ke episode belum terselesaikan yang sama. Pada hari 14, buka satu perkara privat. Perbaiki hubungan tersebut setelah ada bukti baru. Hibah tidak menambahkan penalti.

**DUE-04  Temuan.** Wajibkan kewajiban yang telah diverifikasi, kekurangan pembayaran, pemberitahuan, kesempatan merespons, pemeriksaan pengecualian, dan keputusan manusia yang independen. Batasi insiden hingga satu per episode. Izinkan koreksi dan banding terpisah. Perlakukan bukti pemalsuan sebagai laporan penyalahgunaan tersendiri.

**DUE-05  Pengakuan kontribusi.** Pertahankan satu poin pengakuan global per anggota per bulan UTC dengan kontribusi positif yang telah dikonfirmasi. Hubungkan koreksi. Pembayaran kecil dapat memperoleh pengakuan meskipun jumlah yang jatuh tempo masih belum lunas. Batasi peninjauan penerimaan anggota pada temuan terkini yang relevan.

### Kekekalan dana saat keluar

**END-04  Laporan.** Tampilkan setoran bruto, bantuan yang didanai, bantuan yang diterima, saldo tersedia, tanggal pelepasan, sumber yang ditahan, biaya, dan mekanisme banding secara terpisah. Pertahankan pemulihan secara privat setelah keluar. Jangan pernah memperhitungkan hibah sebagai pengurang dana milik pemilik.

**END-05  Contoh.** Rp100.000 dikurangi Rp20.000 yang telah dibelanjakan menyisakan Rp80.000. Tahan Rp10.000 untuk pembayaran yang telah difinalisasi dan lepaskan Rp70.000. Penyelesaian pembayaran menggunakan dana yang ditahan satu kali. Kegagalan yang terverifikasi melepaskannya. Tidak ada pemilik lain yang mengambil alih hak atas jumlah ini.
