import zlib from 'node:zlib';

// Minimal valid RGB PNG generator (zero external dependencies)
function crc32(buf) {
  let c = 0xffffffff;
  for (let i = 0; i < buf.length; i++) {
    c ^= buf[i];
    for (let k = 0; k < 8; k++) c = (c >>> 1) ^ (0xedb88320 & -(c & 1));
  }
  return (c ^ 0xffffffff) >>> 0;
}

function pngChunk(type, data) {
  const typeBuf = Buffer.from(type, 'ascii');
  const lenBuf = Buffer.alloc(4);
  lenBuf.writeUInt32BE(data.length, 0);
  const crcBuf = Buffer.alloc(4);
  crcBuf.writeUInt32BE(crc32(Buffer.concat([typeBuf, data])), 0);
  return Buffer.concat([lenBuf, typeBuf, data, crcBuf]);
}

export function makePngBuffer(width, height) {
  const signature = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(width, 0);
  ihdr.writeUInt32BE(height, 4);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 2; // RGB
  ihdr[10] = 0;
  ihdr[11] = 0;
  ihdr[12] = 0;

  // Each scanline: filter byte (0) + width * 3 bytes
  const rowLen = 1 + width * 3;
  const raw = Buffer.alloc(rowLen * height, 240);
  for (let y = 0; y < height; y++) raw[y * rowLen] = 0;

  const compressed = zlib.deflateSync(raw);
  return Buffer.concat([
    signature,
    pngChunk('IHDR', ihdr),
    pngChunk('IDAT', compressed),
    pngChunk('IEND', Buffer.alloc(0)),
  ]);
}

export function validSlipFilePayload() {
  return {
    name: 'spm_result_slip.png',
    mimeType: 'image/png',
    buffer: makePngBuffer(400, 300),
  };
}

export function lowResSlipFilePayload() {
  return {
    name: 'blurry_lowres_slip.png',
    mimeType: 'image/png',
    buffer: makePngBuffer(50, 50),
  };
}

export function invalidDocxFilePayload() {
  return {
    name: 'spm_result.docx',
    mimeType: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    buffer: Buffer.from('PK\x03\x04fake-docx-content'),
  };
}
