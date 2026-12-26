# Bitmiş filmin ölçümleri. bash colab/film_olc.sh FILM.mp4 [TEMAS_KLASORU]
f=$1; ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,nb_frames,duration,channels,bit_rate -show_entries format=duration,size -of compact=p=0 $f
ffmpeg -nostdin -hide_banner -i $f -vn -af ebur128=peak=true -f null - 2>&1 | grep -A20 'Summary' | grep -E ' I:|LRA:|Peak:' | tr '\n' ' '; echo
ffmpeg -nostdin -hide_banner -i $f -vn -af silencedetect=n=-45dB:d=1 -f null - 2>&1 | grep -oE 'silence_(start|end): [0-9.]+' | tr '\n' ' '; echo SESSIZLIK
ffmpeg -nostdin -hide_banner -i $f -an -vf "scale=320:-2,blackdetect=d=0.08:pic_th=0.97,freezedetect=n=0.0008:d=0.6" -f null - 2>&1 | grep -oE 'black_start:.*|freeze_(start|end): [0-9.]+' ; echo SIYAH_DONUK
[ -n "$2" ] && { mkdir -p $2; rm -f $2/SON_*.jpg; ffmpeg -nostdin -v error -y -i $f -vf "fps=1/1.5,scale=400:-2,drawtext=text='%{pts\:hms}':fontsize=18:fontcolor=yellow:box=1:boxcolor=black,tile=6x9" -q:v 3 $2/SON_%02d.jpg; ls $2 | grep SON_ | tr '\n' ' '; }
echo OLCUM_TAMAM
