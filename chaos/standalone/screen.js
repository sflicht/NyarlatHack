// NyarlatHack's 80×24 TTY and vt_tiledata stream. See chaos/screen.py.
var Screen = (() => {
  const COLS = 80, ROWS = 24;
  const escape = /\x1b(?:\[([0-9;?]*)[ -/]*([@-~])|[()][0-9A-Za-z]|[=>78DEHMc])/y;

  return class Screen {
    constructor() {
      this.decoder = new TextDecoder('utf-8', {ignoreBOM: true});
      this.pending = '';
      this.ready = false;
      this.x = this.y = 0;
      this.tile = this.bg = this.fg = null;
      // Each cell holds a text character or the tile data as drawn.
      this.cells = Array(COLS * ROWS).fill(' ');
    }

    feed(bytes) {
      if (bytes.length) this.ready = false;
      const text = this.pending + this.decoder.decode(bytes, {stream: true});
      this.pending = '';
      for (let i = 0; i < text.length;) {
        if (text[i] === '\x1b') {
          escape.lastIndex = i;
          const match = escape.exec(text);
          if (match) {
            if (match[2]) this.csi(match[1], match[2]);
            i = escape.lastIndex;
          } else if (text.length - i < 16 ||
                     (text.length - i < 128 && /^\x1b\[[0-9;?]*[ -/]*$/.test(text.slice(i)))) {
            // A split RGB sequence can be longer than a typical escape.
            this.pending = text.slice(i);
            return;
          } else {
            i++;
          }
          continue;
        }
        const ch = String.fromCodePoint(text.codePointAt(i));
        i += ch.length;
        if (ch === '\r') this.x = 0;
        else if (ch === '\n') this.y = Math.min(ROWS - 1, this.y + 1);
        else if (ch === '\b') this.x = Math.max(0, this.x - 1);
        else if (ch >= ' ') {
          if (this.x >= COLS) {
            this.x = 0;
            this.y = Math.min(ROWS - 1, this.y + 1);
          }
          this.cells[this.y * COLS + this.x++] =
            this.item!=null ? {selector:ch,tile:this.item} :
            this.tile === null ? ch : [this.tile, ch, this.bg, this.fg];
          this.item=undefined;
        }
      }
    }

    csi(params, op) {
      if (params.startsWith('?')) return;
      const values = params ? params.split(';').map(Number) : [];
      const n = values[0] || 1;
      switch (op) {
        case 'z': // win/tty/wintty.c, print_vt_code
          if (values[0] === 0) this.tile = values[1] ?? -1;
          else if (values[0] === 1) this.tile = null;
          else if (values[0] === 6) this.item=values[1];
          else if (values[0] === 3) {
            this.ready = true;
            this.echo = this.pendingEcho;
            this.pendingEcho = undefined;
          } else if (values[0] === 5 && values.length === 6) this.pendingEcho = values.slice(1);
          else if (values[0] === 4) {
            this.input = values[1];
            this.arg = values[2];
          }
          break;
        case 'm': this.sgr(params ? values : [0]); break;
        case 'H':
        case 'f':
          this.y = Math.min(ROWS, n) - 1;
          this.x = Math.min(COLS, values[1] || 1) - 1;
          break;
        case 'A': this.y = Math.max(0, this.y - n); break;
        case 'B': this.y = Math.min(ROWS - 1, this.y + n); break;
        case 'C': this.x = Math.min(COLS - 1, this.x + n); break;
        case 'D': this.x = Math.max(0, this.x - n); break;
        case 'J':
        case 'K': {
          const row = this.y * COLS, mode = values[0] || 0;
          let first = op === 'J' ? 0 : row;
          let end = op === 'J' ? this.cells.length : row + COLS;
          if (mode === 0) first = row + this.x;
          if (mode === 1) end = row + Math.min(COLS, this.x + 1);
          this.cells.fill(' ', first, end);
          break;
        }
      }
    }

    sgr(values) {
      for (let i = 0; i < values.length; i++) {
        const v = values[i];
        if (v === 0) this.bg = this.fg = null;
        else if (v === 39) this.fg = null;
        else if (v === 49) this.bg = null;
        else if (v >= 30 && v <= 37) this.fg = v - 30;
        else if (v >= 90 && v <= 97) this.fg = v - 90 + 8;
        else if (v >= 40 && v <= 47) this.bg = v - 40;
        else if (v >= 100 && v <= 107) this.bg = v - 100 + 8;
        else if (v === 38 || v === 48) {
          // Consume extended foreground channels too, including values like 44.
          const type = values[++i];
          if (type === 5 && i + 1 < values.length) {
            if (v === 48) this.bg = values[i + 1];
            i++;
          } else if (type === 2 && i + 3 < values.length) {
            if (v === 48) this.bg = values.slice(i + 1, i + 4);
            i += 3;
          } else {
            if (v === 48) this.bg = null;
            break;
          }
        }
      }
    }

    frame() {
      const lines = [], tiles = [], items = {};
      for (let y = 0; y < ROWS; y++) {
        let line = '';
        for (let x = 0; x < COLS; x++) {
          const cell = this.cells[y * COLS + x];
          if (typeof cell === 'string') line += cell;
          else if (cell.selector) {
            items[cell.selector]=cell.tile;
            line+=cell.selector;
          } else {
            tiles.push([x, y, ...cell]);
            line += ' ';
          }
        }
        lines.push(line.trimEnd());
      }
      return {lines, tiles, ...(Object.keys(items).length ? {items} : {}), echo:this.echo, cursor: [this.x, this.y], ready: this.ready, input:this.input ?? 0, arg:this.arg ?? 0};
    }
  };
})();
