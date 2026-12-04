! dc_conversion.S: conversión AW -> DC del programa de KOF XI (autor original: megavolt, dreamcast-talk.com).
! GENERADO por zones_to_asm.py desde dc_conversion.json; reensambla a los mismos bytes (test_dc_conversion_asm.py).
! Las direcciones son las del juego en RAM (0x8C010000 = inicio del track04). Cada zona sustituye a las instrucciones de Atomiswave.
	.text
	.little

! ---- zona 0x8C010522 (2 B) ----
! AW: `or r4,r0` -> nop. Quita un OR (activación de bits) en el arranque; destino no identificado (interpretación: inicialización propia de Atomiswave).
!   AW 0x8C010522: or r4,r0
	.org 0x522
	nop

! ---- zona 0x8C0211E0 (3 B) ----
! ENTRADA DEL MANDO (literal). El juego borra con este literal un bit de la palabra de botones cuando L supera el umbral.
! AW: 0xFFFDFFFF (bit 17). DC: 0xFFFFFFFE (bit 0 = botón E): L = E en Dreamcast. La capa de botones de este repo lo neutraliza (0xFFFFFFFF) y trata L como Z.
!   AW 0x8C0211E0: .word 0xffff
!   AW 0x8C0211E2: .word 0xfffd
	.org 0x111e0
.L8c0211e0:
	.long 0xfffffffe

! ---- zona 0x8C021248 (11 B) ----
! ENTRADA DEL MANDO (literales). 0x8C021248 = L en la zona intermedia (histéresis), 0x8C02124C = &umbrales (0x8C135150, sin cambio), 0x8C021250 = R pulsado.
! AW: 0xFFFDFFFF / 0xFFFEFFFF. DC: 0xFFFFFFFE (E) en ambos: L y R = E.
!   AW 0x8C021248: .word 0xffff
!   AW 0x8C02124A: .word 0xfffd
!   AW 0x8C02124C: mov.l @(0,r5),r1
!   AW 0x8C02124E: .word 0x8c13
!   AW 0x8C021250: .word 0xffff
!   AW 0x8C021252: fmac fr0,fr15,fr15
	.org 0x11248
.L8c021248:
	.long 0xfffffffe
.L8c02124c:
	.long 0x8c135150
.L8c021250:
	.long 0xfffffffe

! ---- zona 0x8C021288 (83 B) ----
! ENTRADA DEL MANDO: stick analógico -> cruceta. Lee los dos ejes (bytes 4 y 5 de la respuesta Maple) y, si el eje queda a 48 o menos de un extremo,
! activa un bit de dirección (0x40, 0x10, 0x80, 0x20) en r4; luego lo aplica a la palabra de botones salvo que [0x8C13514C] sea distinto de cero.
! También contiene el literal 0x8C0212D8 (R en zona intermedia: DC 0xFFFFFEFF, borra Z) y el puntero a los estados de R (0x8C13516A).
! El original de Atomiswave tiene aquí otra lógica de entrada (no analizada en este documento).
	.org 0x11288
	mov #0,r4
	mov.l @(4,r15),r0
	add #4,r0
	mov.b @r0+,r2
	mov.b @r0+,r3
	extu.b r2,r2
	extu.b r3,r3
	mov #48,r0
	cmp/hi r0,r2
	bt .L8c02129e
	mov #64,r4
.L8c02129e:
	cmp/hi r0,r3
	bt .L8c0212a6
	mov #16,r0
	or r0,r4
.L8c0212a6:
	mov #-48,r0
	extu.b r0,r0
	cmp/hi r2,r0
	bt .L8c0212b4
	mov #-128,r2
	extu.b r2,r2
	or r2,r4
.L8c0212b4:
	cmp/hi r3,r0
	bt .L8c0212bc
	mov #32,r2
	or r2,r4
.L8c0212bc:
	mov.l @(16,r15),r1
	mov.l @(8,r1),r2
	mov.l @(28,pc),r0		! literal fuera de la zona: 0x8C0212DC
	mov.l @r0,r0
	tst r0,r0
	bf .+38
	or r4,r2
	bra .+40
	nop
	.word 0x0000
	.word 0x0000
	.word 0x0000
.L8c0212d4:
	.long 0x8c13516a
.L8c0212d8:
	.long 0xfffffeff

! ---- zona 0x8C0212EC (16 B) ----
! ENTRADA DEL MANDO: epílogo de la función 0x8C021170. Invierte las direcciones activadas (xor con -1), las aplica a la palabra (and), la guarda en la estructura y vuelve.
!   AW 0x8C0212EC: mov #0,r0
!   AW 0x8C0212EE: mov.w r0,@(28,r3)
!   AW 0x8C0212F0: mov.l @(16,r15),r3
!   AW 0x8C0212F2: mov.l @(16,r15),r0
!   AW 0x8C0212F4: mov.l 0x8c021354,r2
!   AW 0x8C0212F6: mov.l @(4,r0),r0
!   AW 0x8C0212F8: tst r2,r0
!   AW 0x8C0212FA: bt 0x8c021308
	.org 0x112ec
	mov #-1,r1
	xor r1,r4
	and r4,r2
	mov.l r2,@(8,r1)
	add #20,r15
	rts
	nop
	nop

! ---- zona 0x8C03E412 (614 B) ----
! DRIVER DE GD-ROM, parte 1 (0x8C03E410). Usa las syscalls del BIOS por el vector 0x8C0000C0 con el patrón de KOS: r7 = 3 inicializar, 2 ejecutar el servidor (mainloop),
! 1 consultar un comando, 0 enviar. Comando 24 = CMD_INIT de la unidad. Inicializa la unidad una vez (bandera 0x12345678 en 0x8C121E58) y después pide al driver
! de 0x8C03F218 que cargue 0x3000 bytes del disco a 0x8C004000, esperando con 0x8C03F2F8. (Interpretación: ese bloque reemplaza a la ventana del cartucho de Atomiswave
! en 0xA0200000; ver las zonas 20 y 25 a 27, que redirigen esa dirección a 0xAC004000.) Sustituye al código de entrada/salida del cartucho original.
! La segunda rutina (0x8C03E510) vuelve a inicializar la unidad y limpia la bandera 0x8C148150. El resto hasta 0x8C03E676 son ceros (lo usa la rutina de cheats).
	.org 0x2e412
	mov.l r8,@-r15
	add #-20,r15
	mov.l .L8c03e4c8,r3
	mov.l .L8c03e4cc,r1
	mov.l @r1,r2
	cmp/eq r3,r2
	bt/s .L8c03e4b6
	mov #0,r0
	tst r5,r5
	bt/s .L8c03e4b6
	mov #-10,r0
	mov r5,r0
	tst #31,r0
	bf/s .L8c03e4b6
	mov #-3,r0
	mov #0,r0
	mov.l .L8c03e4d0,r1
	mov.l .L8c03e4c0,r3
	mov.l .L8c03e4f4,r2
	mov.l r2,@r1
	mov.l r0,@(4,r1)
	mov.l r4,@(8,r1)
	mov.l r5,@(12,r1)
	mov.l .L8c03e4f8,r4
	mov.l r4,@(20,r1)
	add r3,r5
	mov.l r5,@(24,r1)
	mov.l r0,@(32,r1)
	mov.l r0,@(36,r1)
	mov.l r4,@(40,r1)
	mov.l r0,@(44,r1)
	mov r1,r4
	add #48,r4
	mov.l .L8c03e4c4,r6
	mov.l .L8c03e4d4,r3
	jsr @r3
	mov #0,r5
	mov.l .L8c03e4d8,r3
	mov #9,r4
	shll8 r4
	mov.l .L8c03e4dc,r5
	mov #80,r6
	jsr @r3
	mov #0,r7
	mov.l .L8c03e4d0,r1
	mov.l r0,@(28,r1)
	mov.l .L8c03e4e0,r8
	mov.l @r8,r8
	jsr @r8
	mov #3,r7
	mov #24,r4
	mov #0,r5
	jsr @r8
	mov #0,r7
	mov.l r0,@(16,r15)
	tst r0,r0
	bt/s .L8c03e4b6
	mov #-4,r0
.L8c03e486:
	jsr @r8
	mov #2,r7
	mov.l @(16,r15),r4
	mov r15,r5
	jsr @r8
	mov #1,r7
	cmp/eq #0,r0
	bf .L8c03e486
	mov.l .L8c03e4cc,r1
	mov.l .L8c03e4c8,r0
	mov.l r0,@r1
	mov.l .L8c03e4e8,r4
	mov.l .L8c03e4ec,r6
	mov #48,r7
	shll8 r7
	mov.l .L8c03e4e4,r0
	jsr @r0
	mov #3,r5
	mov.l .L8c03e4f0,r8
.L8c03e4ac:
	jsr @r8
	nop
	cmp/eq #0,r0
	bt .L8c03e4ac
	mov #0,r0
.L8c03e4b6:
	add #20,r15
	mov.l @r15+,r8
	lds.l @r15+,pr
	rts
	nop
.L8c03e4c0:
	.long 0x00008000
.L8c03e4c4:
	.long 0x000008c0
.L8c03e4c8:
	.long 0x12345678
.L8c03e4cc:
	.long 0x8c121e58
.L8c03e4d0:
	.long 0x8c148130
.L8c03e4d4:
	.long 0x8c0fc8a0
.L8c03e4d8:
	.long 0x8c0390fc
.L8c03e4dc:
	.long 0x8c03e69a
.L8c03e4e0:
	.long 0x8c0000c0
.L8c03e4e4:
	.long 0x8c03f218
.L8c03e4e8:
	.long 0x8c004000
.L8c03e4ec:
	.long 0x0ffef000
.L8c03e4f0:
	.long 0x8c03f2f8
.L8c03e4f4:
	.long 0x00011000
.L8c03e4f8:
	.long 0x00000424
	.space 20			! relleno de ceros (0x8C03E4FC..0x8C03E510)
	mov.l r8,@-r15
	mov.l r9,@-r15
	sts.l pr,@-r15
	add #-20,r15
	mov.l .L8c03e550,r8
	mov.l @r8,r8
	jsr @r8
	mov #3,r7
	mov #24,r4
	mov #0,r5
	jsr @r8
	mov #0,r7
	mov.l r0,@(16,r15)
	tst r0,r0
	bt .L8c03e53e
.L8c03e52e:
	jsr @r8
	mov #2,r7
	mov.l @(16,r15),r4
	mov r15,r5
	jsr @r8
	mov #1,r7
	cmp/eq #0,r0
	bf .L8c03e52e
.L8c03e53e:
	mov.l .L8c03e554,r1
	mov #0,r0
	mov.l r0,@r1
	add #20,r15
	lds.l @r15+,pr
	mov.l @r15+,r9
	rts
	mov.l @r15+,r8
	nop
.L8c03e550:
	.long 0x8c0000c0
.L8c03e554:
	.long 0x8c148150
	.space 286			! relleno de ceros (0x8C03E558..0x8C03E676)
	nop

! ---- zona 0x8C03EFB6 (2 B) ----
! AW: `cmp/hi r3,r1` -> `clrt`. Anula una comparación (T = 0 siempre); condición de hardware del tablero (interpretación).
!   AW 0x8C03EFB6: cmp/hi r3,r1
	.org 0x2efb6
	clrt

! ---- zona 0x8C03F12A (38 B) ----
! DRIVER DE GD-ROM, envoltorio (0x8C03F12A): si el tamaño (r6) es 0 devuelve 0; si no, multiplica r6 y r7 por 64 (3 x shll2) y salta al driver de lectura de 0x8C03F218.
!   AW 0x8C03F12A: sts.l pr,@-r15
!   AW 0x8C03F12C: add #-12,r15
!   AW 0x8C03F12E: mov.l r4,@(8,r15)
!   AW 0x8C03F130: mov.l r5,@(4,r15)
!   AW 0x8C03F132: mov.l r6,@r15
!   AW 0x8C03F134: mov.l 0x8c03f170,r3
!   AW 0x8C03F136: mov.l @r3,r2
!   AW 0x8C03F138: tst r2,r2
!   AW 0x8C03F13A: bf 0x8c03f144
!   AW 0x8C03F13C: mov.l 0x8c03f174,r1
!   AW 0x8C03F13E: mov.l @r1,r2
!   AW 0x8C03F140: tst r2,r2
!   AW 0x8C03F142: bt 0x8c03f14e
!   AW 0x8C03F144: mov #-1,r0
!   AW 0x8C03F146: add #12,r15
!   AW 0x8C03F148: lds.l @r15+,pr
!   AW 0x8C03F14A: rts
!   AW 0x8C03F14C: nop
!   AW 0x8C03F14E: mov.l @r15,r3
	.org 0x2f12a
	tst r6,r6
	bt .L8c03f146
	mov r6,r7
	mov r5,r6
	mov #0,r5
	mov.l .L8c03f14c,r0
	shll2 r7
	shll2 r7
	shll2 r7
	shll2 r6
	shll2 r6
	shll2 r6
	jmp @r0
	nop
.L8c03f146:
	mov #0,r0
	rts
	nop
.L8c03f14c:
	.long 0x8c03f218

! ---- zona 0x8C03F21A (354 B) ----
! DRIVER DE GD-ROM, lectura (0x8C03F218) y espera (0x8C03F2F8). Comprueba alineación de 32 bytes, arma una petición (comando 28 vía syscall r7 = 0) y espera con el
! mainloop (r7 = 2) y la consulta (r7 = 1) hasta que el estado sea 3; entonces cierra la petición (r7 = 6). 0x8C03F2F8 consulta (r7 = 7) si la transferencia terminó (devuelve 1) o
! la cancela (r7 = 8). (Interpretación: lectura DMA/PIO de sectores del disco a RAM. Los códigos exactos de comando no se verificaron contra el BIOS.)
	.org 0x2f21a
	mov.l r8,@-r15
	mov.l r9,@-r15
	add #-20,r15
	mov r4,r9
	mov.l r5,@(12,r15)
	mov.l r6,@(0,r15)
	mov.l r7,@(4,r15)
	mov.l r7,@(16,r15)
	mov.l .L8c03f340,r8
	mov #-1,r0
	mov #31,r1
	mov.l .L8c03f344,r2
	mov.l @r2,r3
	tst r3,r3
	bf .L8c03f2d4
	mov.l @(4,r2),r3
	tst r3,r3
	bf .L8c03f2d4
	mov #-3,r0
	tst r1,r4
	bf .L8c03f2d4
	tst r1,r7
	bf .L8c03f2d4
	mov r4,r0
	shlr16 r0
	shlr8 r0
	shlr2 r0
	shlr2 r0
	cmp/eq #10,r0
	bt .L8c03f260
	cmp/eq #14,r0
	bt .L8c03f260
	mov.l .L8c03f2e0,r0
	jsr @r0
	mov r7,r5
.L8c03f260:
	mov.l @(4,r15),r1
	mov r1,r2
	mov.l .L8c03f2e4,r0
	mov.l r1,@r0
	shlr8 r1
	shlr2 r1
	shlr r1
	add #1,r1
	mov.l r1,@(4,r15)
	mov.l .L8c03f2e8,r4
	mov.l @(12,r15),r0
	tst r0,r0
	bt .L8c03f27c
	add #34,r4
.L8c03f27c:
	mov.l .L8c03f348,r0
	mov.l @r15,r1
	mov r1,r5
	cmp/hs r0,r1
	bf .L8c03f292
	mov.l .L8c03f350,r2
	sub r2,r1
	mov.l .L8c03f34c,r0
	cmp/hs r0,r5
	bf .L8c03f292
	sub r2,r1
.L8c03f292:
	shlr8 r1
	shlr2 r1
	shlr r1
	add r4,r1
	mov.l r1,@r15
	mov #28,r4
	mov r15,r5
	mov.l @r8,r0
	jsr @r0
	mov #0,r7
	mov.l r0,@(44,r8)
	mov.l .L8c03f344,r1
	mov #1,r2
	mov.l r2,@r1
.L8c03f2ae:
	mov.l @r8,r0
	jsr @r0
	mov #2,r7
	mov.l @(44,r8),r4
	mov r15,r5
	mov.l @r8,r0
	jsr @r0
	mov #1,r7
	cmp/eq #3,r0
	bf .L8c03f2ae
	mov.l @(44,r8),r4
	mov r15,r5
	mov.l r9,@r5
	mov.l @(16,r15),r2
	mov.l r2,@(4,r15)
	mov.l @r8,r0
	jsr @r0
	mov #6,r7
	mov #0,r0
.L8c03f2d4:
	add #20,r15
	mov.l @r15+,r9
	mov.l @r15+,r8
	lds.l @r15+,pr
	rts
	nop
.L8c03f2e0:
	.long 0x8c04eb9a
.L8c03f2e4:
	.long 0x8c121e60
.L8c03f2e8:
	.long 0x0000b18a
	.word 0x0000
	.word 0x0000
	.word 0x0000
	.word 0x0000
	.word 0x0000
	.word 0x0000
.L8c03f2f8:
	mov.l r8,@-r15
	sts.l pr,@-r15
	add #-16,r15
	mov.l .L8c03f340,r8
	mov.l @r8,r0
	jsr @r0
	mov #2,r7
	mov.l @(44,r8),r4
	mov r15,r5
	mov.l @r8,r0
	jsr @r0
	mov #7,r7
	cmp/eq #1,r0
	bt/s .L8c03f338
	mov #0,r0
	mov.l @(44,r8),r4
	mov.l @r8,r0
	jsr @r0
	mov #8,r7
.L8c03f31e:
	mov.l @r8,r0
	jsr @r0
	mov #2,r7
	mov.l @(44,r8),r4
	mov r15,r5
	mov.l @r8,r0
	jsr @r0
	mov #1,r7
	cmp/eq #0,r0
	bf .L8c03f31e
	mov.l .L8c03f344,r1
	mov.l r0,@r1
	mov #1,r0
.L8c03f338:
	add #16,r15
	lds.l @r15+,pr
	rts
	mov.l @r15+,r8
.L8c03f340:
	.long 0x8c0000c0
.L8c03f344:
	.long 0x8c148150
.L8c03f348:
	.long 0x08000000
.L8c03f34c:
	.long 0x10000000
.L8c03f350:
	.long 0x02000000
	.space 16			! relleno de ceros (0x8C03F354..0x8C03F364)
	mov.l .L8c03f36c,r0
	jmp @r0
	nop
	nop
.L8c03f36c:
	.long 0x8c03e510
	.word 0x0000
	.word 0x0000
	nop
	nop
	bra .L8c03f2f8
	nop

! ---- zona 0x8C03F542 (2 B) ----
! AW: `cmp/hi r3,r0` -> `clrt`. Anula una comparación (interpretación: estado del hardware de Atomiswave).
!   AW 0x8C03F542: cmp/hi r3,r0
	.org 0x2f542
	clrt

! ---- zona 0x8C03F880 (2 B) ----
! AW: `cmp/hi r3,r0` -> `clrt`. Ídem.
!   AW 0x8C03F880: cmp/hi r3,r0
	.org 0x2f880
	clrt

! ---- zona 0x8C03FB56 (2 B) ----
! AW: `cmp/hi r3,r0` -> `clrt`. Ídem.
!   AW 0x8C03FB56: cmp/hi r3,r0
	.org 0x2fb56
	clrt

! ---- zona 0x8C05A95A (4 B) ----
! AW: `mov.l lit,r3 ; jsr @r3` -> nop nop. Se quita una llamada a una función del tablero (no identificada).
!   AW 0x8C05A95A: mov.l 0x8c05a9ac,r3
!   AW 0x8C05A95C: jsr @r3
	.org 0x4a95a
	nop
	nop

! ---- zona 0x8C06665A (1 B) ----
! AW: `mov #0,r2` -> `mov #-1,r2`. Cambia una constante (0 -> -1); propósito no identificado.
!   AW 0x8C06665A: mov #0,r2
	.org 0x5665a
	mov #-1,r2

! ---- zona 0x8C0B9084 (2 B) ----
! AW: `or r1,r0` -> nop. Quita un OR de bits (interpretación: configuración de hardware de Atomiswave).
!   AW 0x8C0B9084: or r1,r0
	.org 0xa9084
	nop

! ---- zona 0x8C0B9108 (2 B) ----
! AW: `or r2,r1` -> nop. Ídem.
!   AW 0x8C0B9108: or r2,r1
	.org 0xa9108
	nop

! ---- zona 0x8C0D58B6 (28 B) ----
! AW: dos llamadas seguidas (la primera con r4 = -1; la segunda con tres argumentos apilados: 29, 15 y un literal) -> 14 nops. Se anulan; no identificadas (interpretación: inicialización de hardware o audio propia de Atomiswave).
!   AW 0x8C0D58B6: mov #-1,r4
!   AW 0x8C0D58B8: mov.l 0x8c0d58e4,r3
!   AW 0x8C0D58BA: jsr @r3
!   AW 0x8C0D58BC: nop
!   AW 0x8C0D58BE: mov.l 0x8c0d58e8,r2
!   AW 0x8C0D58C0: mov.l r2,@-r15
!   AW 0x8C0D58C2: mov #29,r3
!   AW 0x8C0D58C4: mov.l r3,@-r15
!   AW 0x8C0D58C6: mov #15,r1
!   AW 0x8C0D58C8: mov.l r1,@-r15
!   AW 0x8C0D58CA: mov.l 0x8c0d58ec,r3
!   AW 0x8C0D58CC: jsr @r3
!   AW 0x8C0D58CE: nop
!   AW 0x8C0D58D0: add #12,r15
	.org 0xc58b6
	nop
	nop
	nop
	nop
	nop
	nop
	nop
	nop
	nop
	nop
	nop
	nop
	nop
	nop

! ---- zona 0x8C0D5926 (28 B) ----
! Ídem 0x8C0D58B6 (segunda copia de la misma secuencia).
!   AW 0x8C0D5926: mov #-1,r4
!   AW 0x8C0D5928: mov.l 0x8c0d5950,r2
!   AW 0x8C0D592A: jsr @r2
!   AW 0x8C0D592C: nop
!   AW 0x8C0D592E: mov.l 0x8c0d5954,r3
!   AW 0x8C0D5930: mov.l r3,@-r15
!   AW 0x8C0D5932: mov #29,r2
!   AW 0x8C0D5934: mov.l r2,@-r15
!   AW 0x8C0D5936: mov #15,r1
!   AW 0x8C0D5938: mov.l r1,@-r15
!   AW 0x8C0D593A: mov.l 0x8c0d5958,r3
!   AW 0x8C0D593C: jsr @r3
!   AW 0x8C0D593E: nop
!   AW 0x8C0D5940: add #12,r15
	.org 0xc5926
	nop
	nop
	nop
	nop
	nop
	nop
	nop
	nop
	nop
	nop
	nop
	nop
	nop
	nop

! ---- zona 0x8C0E914A (16 B) ----
! AW: compara un contador global (literal 0x8C0E91E0) con un argumento de la pila y lo limita. DC: otra secuencia de 16 bytes (sin analizar en detalle). Propósito no identificado.
!   AW 0x8C0E914A: mov.l @(8,r15),r0
!   AW 0x8C0E914C: mov.l 0x8c0e91e0,r2
!   AW 0x8C0E914E: mov.l @r2,r1
!   AW 0x8C0E9150: cmp/ge r0,r1
!   AW 0x8C0E9152: bt 0x8c0e915a
!   AW 0x8C0E9154: mov.l 0x8c0e91e0,r1
!   AW 0x8C0E9156: mov.l @r1,r2
!   AW 0x8C0E9158: mov.l r2,@(8,r15)
	.org 0xd914a
	add #-4,r2
	mov.l @r2,r3
	bra .+12
	mov.l r3,@(8,r15)
	nop
	nop
	nop
	nop

! ---- zona 0x8C0F4BD2 (2 B) ----
! AW: `mov.b @r1,r0` -> `mov #15,r0` (0xE00F). Sustituye una lectura de memoria por una constante; propósito no identificado.
!   AW 0x8C0F4BD2: mov.b @r1,r0
	.org 0xe4bd2
	mov #15,r0

! ---- zona 0x8C0FBBCD (19 B) ----
! REDIRECCIÓN DEL CARTUCHO. El literal 0xA0200000 (ventana del cartucho de Atomiswave, alias sin caché) pasa a 0xAC004000 (el bloque que carga el driver de GD-ROM).
! Los otros dos literales (0x8C0FC8A0, 0x8C0F65E8) no cambian. La función siguiente (0x8C0FBBD8) queda anulada: `nop nop rts nop`.
!   AW 0x8C0FBBCC: .word 0x0000
!   AW 0x8C0FBBCE: bra 0x8c0fbc12
!   AW 0x8C0FBBD0: tst #160,r0
!   AW 0x8C0FBBD2: .word 0x8c0f
!   AW 0x8C0FBBD4: swap.b r14,r5
!   AW 0x8C0FBBD6: .word 0x8c0f
!   AW 0x8C0FBBD8: add #-16,r15
!   AW 0x8C0FBBDA: mov.l r4,@(12,r15)
!   AW 0x8C0FBBDC: mov r15,r2
!   AW 0x8C0FBBDE: add #11,r2
	.org 0xebbcc
.L8c0fbbcc:
	.long 0xac004000
.L8c0fbbd0:
	.long 0x8c0fc8a0
.L8c0fbbd4:
	.long 0x8c0f65e8
	nop
	nop
	rts
	nop

! ---- zona 0x8C0FBC5E (8 B) ----
! FUNCIÓN ANULADA (0x8C0FBC5C): AW tiene un prólogo normal; DC: `nop nop rts nop`, así que devuelve de inmediato. (Interpretación: acceso a hardware propio de Atomiswave.)
!   AW 0x8C0FBC5E: sts.l pr,@-r15
!   AW 0x8C0FBC60: add #-32,r15
!   AW 0x8C0FBC62: mov r15,r3
!   AW 0x8C0FBC64: add #31,r3
	.org 0xebc5e
	nop
	nop
	rts
	nop

! ---- zona 0x8C0FBD72 (8 B) ----
! FUNCIÓN ANULADA (0x8C0FBD70): igual que 0x8C0FBC5E.
!   AW 0x8C0FBD72: sts.l pr,@-r15
!   AW 0x8C0FBD74: add #-8,r15
!   AW 0x8C0FBD76: mov.l r4,@(4,r15)
!   AW 0x8C0FBD78: mov r15,r1
	.org 0xebd72
	nop
	nop
	rts
	nop

! ---- zona 0x8C0FBDAC (8 B) ----
! FUNCIÓN ANULADA (0x8C0FBDAC): igual.
!   AW 0x8C0FBDAC: sts.l pr,@-r15
!   AW 0x8C0FBDAE: add #-8,r15
!   AW 0x8C0FBDB0: mov r15,r3
!   AW 0x8C0FBDB2: add #7,r3
	.org 0xebdac
	nop
	nop
	rts
	nop

! ---- zona 0x8C0FBE2C (8 B) ----
! FUNCIÓN ANULADA (0x8C0FBE2C): igual.
!   AW 0x8C0FBE2C: sts.l pr,@-r15
!   AW 0x8C0FBE2E: add #-20,r15
!   AW 0x8C0FBE30: mov r15,r2
!   AW 0x8C0FBE32: add #19,r2
	.org 0xebe2c
	nop
	nop
	rts
	nop

! ---- zona 0x8C0FD125 (3 B) ----
! REDIRECCIÓN DEL CARTUCHO: literal 0xA0200000 -> 0xAC004000 (ver 0x8C0FBBCD).
!   AW 0x8C0FD124: .word 0x0000
!   AW 0x8C0FD126: bra 0x8c0fd16a
	.org 0xed124
.L8c0fd124:
	.long 0xac004000

! ---- zona 0x8C0FD195 (3 B) ----
! REDIRECCIÓN DEL CARTUCHO: literal 0xA0200000 -> 0xAC004000.
!   AW 0x8C0FD194: .word 0x0000
!   AW 0x8C0FD196: bra 0x8c0fd1da
	.org 0xed194
.L8c0fd194:
	.long 0xac004000

! ---- zona 0x8C0FD255 (3 B) ----
! REDIRECCIÓN DEL CARTUCHO: literal 0xA0200000 -> 0xAC004000.
!   AW 0x8C0FD254: .word 0x0000
!   AW 0x8C0FD256: bra 0x8c0fd29a
	.org 0xed254
.L8c0fd254:
	.long 0xac004000

