# Open-source code in vendor/

- `pitchy.js` bundles **Pitchy 4.1.0** by Ian Johnson (MIT licence, https://github.com/ianprime0509/pitchy), which finds the pitch of a voice with the McLeod pitch method, and **fft.js 4.0.4** by Fedor Indutny (MIT licence, https://github.com/indutny/fft.js), which Pitchy uses.  The app draws the melody line on each phrase with it, right on the device.  It was bundled with esbuild into one file that sets `window.Pitchy`, so the app works offline.

MIT licence (both):

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
