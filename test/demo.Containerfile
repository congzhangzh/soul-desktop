# The clean Debian of the tests, with two more apps for the dock and the tool that makes the moving picture
FROM soul-test
RUN apt-get update -q && apt-get install -y -q --no-install-recommends nautilus gnome-text-editor webp librsvg2-common fonts-cantarell
