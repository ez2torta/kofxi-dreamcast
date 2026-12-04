"""
Atomiswave ROM Board Encryption/Decryption Engine

Ported from Flycast's awcartridge.cpp, originally from MAME.
License: BSD-3-Clause (original MAME code by Olivier Galibert, Andreas Naive)

La encriptación Atomiswave usa una clave de 8 bits descompuesta en:
  - bits 0-3: índice en la tabla XOR (16 posibles, 11 usados)
  - bits 4-5: índice en la tabla de S-boxes (4 sets)
  - bits 6-7: índice en la tabla de permutaciones (4 permutaciones)

La encriptación es dependiente de la dirección: la misma palabra encriptada
en diferentes direcciones produce diferentes resultados al desencriptar.
Solo los 16 bits bajos de la dirección afectan el cifrado (ciclo de 128 KB).
"""

import array
import struct
import sys


class AWCrypto:
    PERMUTATION_TABLE = [
        [14, 1, 11, 15, 7, 3, 8, 13, 0, 4, 2, 12, 6, 10, 5, 9],
        [8, 10, 1, 3, 7, 4, 11, 2, 5, 15, 6, 0, 12, 13, 9, 14],
        [4, 5, 9, 6, 1, 13, 7, 11, 10, 0, 14, 12, 8, 15, 2, 3],
        [12, 7, 11, 2, 0, 5, 15, 6, 1, 8, 14, 4, 9, 13, 3, 10],
    ]

    SBOXES_TABLE = [
        {
            'S0': [11,8,6,25,2,7,23,28,5,10,21,20,1,26,17,19,14,27,22,30,15,4,9,24,31,3,16,12,0,18,29,13],
            'S1': [13,5,9,6,4,2,11,10,12,0,8,1,3,14,15,7],
            'S2': [1,13,11,3,8,7,9,10,12,15,4,14,0,5,6,2],
            'S3': [3,0,5,6,2,4,1,7],
        },
        {
            'S0': [9,15,28,7,13,24,2,23,21,1,22,16,18,8,17,31,27,6,30,12,4,20,5,19,0,25,3,29,10,14,11,26],
            'S1': [5,2,13,11,8,6,12,1,4,3,0,10,14,15,7,9],
            'S2': [11,6,10,0,12,1,8,14,2,9,13,3,7,4,15,5],
            'S3': [1,5,6,2,4,7,3,0],
        },
        {
            'S0': [17,25,29,27,5,11,10,21,2,8,13,0,30,3,14,16,22,1,7,15,31,18,4,20,9,19,26,24,23,28,12,6],
            'S1': [15,3,2,11,7,14,6,12,1,13,0,8,9,4,10,5],
            'S2': [6,12,5,7,4,8,2,3,1,14,13,11,9,10,0,15],
            'S3': [5,1,0,3,4,6,2,7],
        },
        {
            'S0': [7,21,9,20,10,28,31,11,16,15,14,30,27,23,5,25,0,22,24,2,6,17,3,18,4,12,13,19,26,1,29,8],
            'S1': [10,6,5,1,13,0,9,2,15,14,7,11,8,3,12,4],
            'S2': [8,6,15,13,2,7,1,3,11,0,14,10,4,5,12,9],
            'S3': [6,5,4,1,0,2,3,7],
        },
    ]

    XOR_TABLE = [
        0x0000, 0x0000, 0x97CF, 0x4BE3,
        0x2255, 0x8DD6, 0x0000, 0xC6A2,
        0xA1E8, 0xB3BF, 0x3B1A, 0x547A,
        0x0000, 0x935F, 0x0000, 0x0000,
    ]

    ADDR_SWAP_VEC = [13, 5, 2, 14, 10, 9, 4, 15, 11, 6, 1, 12, 8, 7, 3, 0]

    def __init__(self, key):
        self.key = key & 0xFF
        self._xor_val = self.XOR_TABLE[key & 0xf]
        self._pbox = self.PERMUTATION_TABLE[key >> 6]
        sbox_set = self.SBOXES_TABLE[(key >> 4) & 3]

        self._S0 = sbox_set['S0']
        self._S1 = sbox_set['S1']
        self._S2 = sbox_set['S2']
        self._S3 = sbox_set['S3']

        self._inv_S0 = self._invert_sbox(self._S0)
        self._inv_S1 = self._invert_sbox(self._S1)
        self._inv_S2 = self._invert_sbox(self._S2)
        self._inv_S3 = self._invert_sbox(self._S3)

        # text_swap_vec = reversed pbox (pbox[15], pbox[14], ..., pbox[0])
        self._text_swap_vec = [self._pbox[15 - i] for i in range(16)]
        self._inv_text_swap_vec = self._make_inv_text_vec()

        # Precomputar lookup tables (65536 entradas cada una)
        print("Inicializando tablas de criptografía...", end=" ", flush=True)
        self._text_swap_lut = [self._bitswap16(v, self._text_swap_vec) for v in range(65536)]
        self._inv_text_swap_lut = [self._bitswap16(v, self._inv_text_swap_vec) for v in range(65536)]
        self._addr_xor_lut = [self._bitswap16(a, self.ADDR_SWAP_VEC) for a in range(65536)]
        print("OK", flush=True)

    @staticmethod
    def _invert_sbox(sbox):
        inv = [0] * len(sbox)
        for i, v in enumerate(sbox):
            inv[v] = i
        return inv

    @staticmethod
    def _bitswap16(val, vec):
        ret = 0
        for i in range(16):
            ret |= ((val >> vec[i]) & 1) << (15 - i)
        return ret

    def _make_inv_text_vec(self):
        """Calcula el vector de permutación inversa para bitswap16.

        Forward:  out_bit[j] = in_bit[pbox[j]]
        Inverse:  in_bit[k]  = out_bit[inv_pbox[k]]
        Para bitswap16: inv_vec[m] = inv_pbox[15-m]
        """
        inv_pbox = [0] * 16
        for j in range(16):
            inv_pbox[self._pbox[j]] = j
        return [inv_pbox[15 - m] for m in range(16)]

    def decrypt_word(self, cipher, address):
        """Desencripta una sola palabra de 16 bits."""
        aux = self._text_swap_lut[cipher & 0xFFFF]
        aux ^= self._addr_xor_lut[address & 0xFFFF]
        return (
            (self._S3[aux >> 13] << 13) |
            (self._S2[(aux >> 9) & 0xf] << 9) |
            (self._S1[(aux >> 5) & 0xf] << 5) |
            self._S0[aux & 0x1f]
        ) ^ self._xor_val

    def encrypt_word(self, plain, address):
        """Encripta una sola palabra de 16 bits (inverso de decrypt)."""
        val = plain ^ self._xor_val
        b0 = self._inv_S0[val & 0x1f]
        b1 = self._inv_S1[(val >> 5) & 0xf]
        b2 = self._inv_S2[(val >> 9) & 0xf]
        b3 = self._inv_S3[val >> 13]
        aux = (b3 << 13) | (b2 << 9) | (b1 << 5) | b0
        aux ^= self._addr_xor_lut[address & 0xFFFF]
        return self._inv_text_swap_lut[aux]

    def decrypt_buffer(self, data, base_word_addr=0, callback=None):
        """Desencripta un buffer de bytes completo.

        Args:
            data: bytes encriptados (debe tener longitud par)
            base_word_addr: dirección de palabra base (byte_offset / 2)
            callback: función(current, total) para reportar progreso
        """
        words = array.array('H')
        words.frombytes(data[:len(data) & ~1])
        n = len(words)

        result = array.array('H', b'\x00\x00' * n)

        text_lut = self._text_swap_lut
        addr_lut = self._addr_xor_lut
        S0, S1, S2, S3 = self._S0, self._S1, self._S2, self._S3
        xor_val = self._xor_val

        chunk = 0x10000
        for i in range(n):
            aux = text_lut[words[i]] ^ addr_lut[(base_word_addr + i) & 0xFFFF]
            result[i] = (
                (S3[aux >> 13] << 13) |
                (S2[(aux >> 9) & 0xf] << 9) |
                (S1[(aux >> 5) & 0xf] << 5) |
                S0[aux & 0x1f]
            ) ^ xor_val
            if callback and (i + 1) % chunk == 0:
                callback(i + 1, n)

        return result.tobytes()

    def encrypt_buffer(self, data, base_word_addr=0, callback=None):
        """Encripta un buffer de bytes completo (inverso de decrypt_buffer)."""
        words = array.array('H')
        words.frombytes(data[:len(data) & ~1])
        n = len(words)

        result = array.array('H', b'\x00\x00' * n)

        inv_lut = self._inv_text_swap_lut
        addr_lut = self._addr_xor_lut
        iS0, iS1, iS2, iS3 = self._inv_S0, self._inv_S1, self._inv_S2, self._inv_S3
        xor_val = self._xor_val

        chunk = 0x10000
        for i in range(n):
            val = words[i] ^ xor_val
            b0 = iS0[val & 0x1f]
            b1 = iS1[(val >> 5) & 0xf]
            b2 = iS2[(val >> 9) & 0xf]
            b3 = iS3[val >> 13]
            aux = (b3 << 13) | (b2 << 9) | (b1 << 5) | b0
            aux ^= addr_lut[(base_word_addr + i) & 0xFFFF]
            result[i] = inv_lut[aux]
            if callback and (i + 1) % chunk == 0:
                callback(i + 1, n)

        return result.tobytes()

    def verify(self):
        """Auto-test: verifica que encrypt(decrypt(x)) == x para valores aleatorios."""
        import random
        print("Verificando round-trip encrypt/decrypt...", end=" ", flush=True)
        for _ in range(50000):
            cipher = random.randint(0, 65535)
            addr = random.randint(0, 65535)
            plain = self.decrypt_word(cipher, addr)
            re_cipher = self.encrypt_word(plain, addr)
            if re_cipher != cipher:
                print(f"FALLO: cipher={cipher:#06x} addr={addr:#06x} → plain={plain:#06x} → re_cipher={re_cipher:#06x}")
                return False
            re_plain = self.decrypt_word(re_cipher, addr)
            if re_plain != plain:
                print(f"FALLO round-trip en decrypt")
                return False
        print("OK (50000 tests pasados)", flush=True)
        return True
