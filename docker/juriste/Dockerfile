# L'image du Juriste (PO-3, DO-P8) : python et pymupdf, rien d'autre. Aucun secret, aucun COPY.
#
# La construction est le geste AS21 du Monarque, depuis son terminal, sur l'export du commit jugé.
# L'étiquette porte les douze premiers signes du commit jugé (c, tiré du commit de 40 signes) :
#   c=$(printf '%.12s' "$C") && docker build -t "empire-juriste:$c" "$X/docker/juriste"
# où X est l'export du commit jugé, et docker/juriste le contexte de construction.
#
# Base épinglée par une version de correctif : la construction le prouve, une étiquette absente
# arrête la ligne. pymupdf 1.28.2 est la version que Hermes porte aujourd'hui.
FROM python:3.13.9-slim

RUN pip install --no-cache-dir pymupdf==1.28.2

WORKDIR /work
