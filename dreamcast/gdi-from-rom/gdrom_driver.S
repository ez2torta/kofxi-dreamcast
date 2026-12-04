! gdrom_driver.S: driver de GD-ROM PROPIO (experimental) para la conversión AW -> DC de KOF XI.
!
! Reemplaza, sin copiar bytes de megavolt, la capa baja del módulo de ROM del juego (0x8C03E410..0x8C03F37F). Se escribió a partir del
! CONTRATO medido en el programa de Atomiswave y descrito en docs/research/runtime/dreamcast-driver-gdrom-contrato-2026-11-23.md (+ adendas),
! de la API de syscalls GD-ROM de KOS (numeración r7: 0 enviar, 1 consultar, 2 mainloop, 3 init, 6 transferencia DMA, 7 consultar DMA,
! 8 abortar) y del banco de pruebas dreamcast/gdi-from-rom/gdrom_bench.py. Ver NOTICE.md: el contrato y las direcciones del juego son los que
! impone el programa original, así que la estructura se parece a la de cualquier implementación que lo cumpla.
!
! Interfaz que se conserva (el resto del juego la llama):
!   0x8C03E410 init(r4, r5)             r5 = búfer de trabajo alineado a 32; devuelve 0 / -10 / -3 / -4
!   0x8C03E510 reset()                  reinicia la unidad; también es dma_abort (0x8C03F364 salta aquí)
!   0x8C03F12A wrap(dest, record, n)    lectura por records de 64 B -> read()
!   0x8C03F218 read(dest, flag, off, len)   envía la lectura y arranca el DMA; NO espera a que termine
!   (poll)     0x8C03F374 salta a poll(): 0 mientras el DMA sigue; al terminar aborta el pedido y devuelve 1
!
! Diferencias deliberadas con la referencia (cubiertas en test_own_driver.py):
!   * lee exactamente ceil(len/2048) sectores (la referencia lee uno de más);
!   * un fallo del BIOS al pedir o al esperar el streaming devuelve -4 en vez de quedarse en un bucle infinito;
!   * wrap enmascara el índice de record a 16 bits (el registro del hardware original era de 16 bits).
! La dirección del vector del BIOS (0x8C0000C0) y la convención (r4/r5 argumentos, r7 función, r6 sin tocar) son las de la referencia, que
! ya se probó en consola; no se cambian.
	.text
	.little

! ---------------------------------------------------------------- init
	.org 0x2e410
init:
	sts.l	pr,@-r15
	mov.l	r8,@-r15
	add	#-20,r15			! [16] = id del pedido
	mov.l	.Lmagic,r3
	mov.l	.Linitflag,r1
	mov.l	@r1,r2
	cmp/eq	r3,r2
	bf	.Lchk5
	bra	.Linit_exit
	mov	#0,r0				! ya inicializado
.Lchk5:
	tst	r5,r5
	bf	.Lchkal
	bra	.Linit_exit
	mov	#-10,r0				! sin búfer de trabajo
.Lchkal:
	mov	r5,r0
	tst	#31,r0
	bt	.Lsetup
	bra	.Linit_exit
	mov	#-3,r0				! búfer desalineado
.Lsetup:
	mov.l	.Lstate,r1			! estado del módulo (0x8C148130)
	mov	#0,r0
	mov.l	.Lc11000,r2
	mov.l	r2,@r1				! +0x00
	mov.l	r0,@(4,r1)
	mov.l	r4,@(8,r1)			! +0x08 r4 (cantidad de unidades)
	mov.l	r5,@(12,r1)			! +0x0C búfer de trabajo
	mov.l	.Lc424,r2
	mov.l	r2,@(20,r1)			! +0x14 contexto del lector
	mov.l	.Lc8000,r3
	add	r3,r5
	mov.l	r5,@(24,r1)			! +0x18 tabla de handles = búfer + 0x8000
	mov.l	r0,@(32,r1)			! +0x20 DMA activo
	mov.l	r0,@(36,r1)			! +0x24 operación ocupada
	mov.l	r2,@(40,r1)			! +0x28
	mov.l	r0,@(44,r1)			! +0x2C cantidad de streams
	mov	r1,r4
	add	#48,r4				! limpia las ranuras de petición (0x8C148160, 0x8C0 bytes)
	mov.l	.Lc8c0,r6
	mov.l	.Lmemset,r3
	jsr	@r3
	mov	#0,r5
	mov.l	.Lc900,r4			! registra el despachador con id 0x900, tamaño 0x50
	mov.l	.Ldispatch,r5
	mov	#80,r6
	mov.l	.Lreg,r3
	jsr	@r3
	mov	#0,r7
	mov.l	.Lstate,r1
	mov.l	r0,@(28,r1)			! +0x1C resultado del registro
	mov.l	.Lvec,r8
	mov.l	@r8,r8				! r8 = entrada del BIOS
	jsr	@r8
	mov	#3,r7				! init del sistema GD
	mov	#24,r4				! comando INIT de la unidad
	mov	#0,r5
	jsr	@r8
	mov	#0,r7
	mov.l	r0,@(16,r15)
	tst	r0,r0
	bf	.Linit_wait
	bra	.Linit_exit
	mov	#-4,r0				! el BIOS rechazó el pedido
.Linit_wait:
	jsr	@r8
	mov	#2,r7				! mainloop
	mov.l	@(16,r15),r4
	mov	r15,r5
	jsr	@r8
	mov	#1,r7				! consultar; 0 = el pedido ya no existe = terminó
	cmp/eq	#0,r0
	bf	.Linit_wait
	mov.l	.Linitflag,r1
	mov.l	.Lmagic,r0
	mov.l	r0,@r1				! marca "inicializado"
	mov.l	.Lnv_dest,r4			! imagen inicial de la NVRAM: 0x3000 B del final de track03 -> 0x8C004000
	mov	#3,r5				! índice de record 3 (suma 34 sectores)
	mov.l	.Lnv_off,r6
	mov.l	.Lnv_len,r7
	mov.l	.Lread,r0
	jsr	@r0
	nop
.Linit_poll:
	mov.l	.Lpoll,r1
	jsr	@r1
	nop
	cmp/eq	#0,r0
	bt	.Linit_poll
	mov	#0,r0
.Linit_exit:
	add	#20,r15
	mov.l	@r15+,r8
	lds.l	@r15+,pr
	rts
	nop
	.align	2
.Lmagic:	.long	0x12345678
.Linitflag:	.long	0x8c121e58
.Lstate:	.long	0x8c148130
.Lc11000:	.long	0x00011000
.Lc424:		.long	0x00000424
.Lc8000:	.long	0x00008000
.Lc8c0:		.long	0x000008c0
.Lc900:		.long	0x00000900
.Lmemset:	.long	0x8c0fc8a0
.Ldispatch:	.long	0x8c03e69a
.Lreg:		.long	0x8c0390fc
.Lvec:		.long	0x8c0000c0
.Lnv_dest:	.long	0x8c004000
.Lnv_off:	.long	0x0ffef000
.Lnv_len:	.long	0x00003000
.Lread:		.long	read
.Lpoll:		.long	poll
init_end:

! ---------------------------------------------------------------- reset (= dma_abort del juego)
	.org 0x2e510
reset:
	mov.l	r8,@-r15
	sts.l	pr,@-r15
	add	#-20,r15
	mov.l	.Lvec_r,r8
	mov.l	@r8,r8
	jsr	@r8
	mov	#3,r7
	mov	#24,r4
	mov	#0,r5
	jsr	@r8
	mov	#0,r7
	mov.l	r0,@(16,r15)
	tst	r0,r0
	bt	.Lreset_done
.Lreset_wait:
	jsr	@r8
	mov	#2,r7
	mov.l	@(16,r15),r4
	mov	r15,r5
	jsr	@r8
	mov	#1,r7
	cmp/eq	#0,r0
	bf	.Lreset_wait
.Lreset_done:
	mov.l	.Lflag_r,r1
	mov	#0,r0
	mov.l	r0,@r1				! DMA activo = 0
	add	#20,r15
	lds.l	@r15+,pr
	rts
	mov.l	@r15+,r8
	.align	2
.Lvec_r:	.long	0x8c0000c0
.Lflag_r:	.long	0x8c148150
reset_end:

! ---------------------------------------------------------------- wrap
	.org 0x2f12a
wrap:
	tst	r6,r6
	bt	.Lwrap_zero
	extu.w	r5,r5				! índice de record de 16 bits
	mov	r6,r7				! largo = n * 64
	shll2	r7
	shll2	r7
	shll2	r7
	mov	r5,r6				! offset = record * 64
	shll2	r6
	shll2	r6
	shll2	r6
	mov.l	.Lread_w,r0
	jmp	@r0
	mov	#0,r5				! flag 0
.Lwrap_zero:
	rts
	mov	#0,r0
	.align	2
.Lread_w:	.long	read
wrap_end:

! ---------------------------------------------------------------- poll
poll:
	mov.l	r8,@-r15
	sts.l	pr,@-r15
	add	#-16,r15
	mov.l	.Lvec_p,r8
	mov.l	@r8,r8
	jsr	@r8
	mov	#2,r7				! mainloop
	mov.l	.Lid_p,r1
	mov.l	@r1,r4
	mov	r15,r5
	jsr	@r8
	mov	#7,r7				! ¿transferencia en curso? 1 = sí
	cmp/eq	#1,r0
	bf	.Lpoll_done
	bra	.Lpoll_exit
	mov	#0,r0
.Lpoll_done:
	mov.l	.Lid_p,r1
	mov.l	@r1,r4
	jsr	@r8
	mov	#8,r7				! abortar el pedido (cierra el streaming)
.Lpoll_wait:
	jsr	@r8
	mov	#2,r7
	mov.l	.Lid_p,r1
	mov.l	@r1,r4
	mov	r15,r5
	jsr	@r8
	mov	#1,r7
	cmp/eq	#0,r0				! 0 = el pedido ya no existe
	bf	.Lpoll_wait
	mov.l	.Lflag_p,r1
	mov	#0,r0
	mov.l	r0,@r1				! DMA activo = 0
	mov	#1,r0
.Lpoll_exit:
	add	#16,r15
	lds.l	@r15+,pr
	rts
	mov.l	@r15+,r8
	.align	2
.Lvec_p:	.long	0x8c0000c0
.Lid_p:		.long	id_slot
.Lflag_p:	.long	0x8c148150
id_slot:	.long	0			! id del pedido en curso (lo escribe read, lo lee poll)
poll_end:


! ---------------------------------------------------------------- bloque del toggle de audio (zona muerta de AW, sin referencias externas)
! {magic 'INTR', sel, lo, hi, delta1, delta2}: los escribe el builder (make_gdi.py); sel lo escribe el loader (0 = sin redirección).
! lo/hi = rango de FAD (sectores) de la música alternativa en el disco, tal como los calcula la ruta normal (flag y huecos de banco ya
! aplicados); delta1/delta2 = sectores que hay que sumar para ir a la copia PS2 / PS2 arrange.
	.org 0x2f1b0
intro_blk:
	.long	0x52544e49			! 'INTR'
	.long	0				! sel
	.long	0				! lo (FAD)
	.long	0				! hi (FAD)
	.long	0				! delta1 (sectores hasta la copia 1)
	.long	0				! delta2 (sectores hasta la copia 2)
intro_blk_end:

! ---------------------------------------------------------------- read
	.org 0x2f218
read:
	sts.l	pr,@-r15
	mov.l	r8,@-r15
	mov.l	r9,@-r15
	mov.l	r10,@-r15
	add	#-20,r15			! [0..15] parámetros y estado, [16] id
	mov	r4,r9				! destino
	mov	r7,r10				! largo
	mov.l	.Lflag_a,r2
	mov.l	@r2,r3
	tst	r3,r3
	bf	.Lread_m1
	mov.l	@(4,r2),r3			! 0x8C148154 operación ocupada
	tst	r3,r3
	bf	.Lread_m1
	mov	r4,r0
	tst	#31,r0
	bf	.Lread_m3
	mov	r7,r0
	tst	#31,r0
	bf	.Lread_m3
	! sector = 0xB18A + (flag ? 34 : 0) + ((off - huecos) >> 11)
	mov	r6,r1
	mov.l	.Lgap1,r0			! 0x08000000: segundo banco
	cmp/hs	r0,r6
	bf	.Lread_nogap
	mov.l	.Lhole,r2			! 0x02000000
	sub	r2,r1
	mov.l	.Lgap2,r0			! 0x10000000: tercer banco
	cmp/hs	r0,r6
	bf	.Lread_nogap
	sub	r2,r1
	mov.l	.Lgap3,r0			! 0x18000000: cuarto banco (zona virtual de la música)
	cmp/hs	r0,r6
	bf	.Lread_nogap
	sub	r2,r1
.Lread_nogap:
	shlr8	r1
	shlr2	r1
	shlr	r1				! >> 11
	mov.l	.Lbase,r2
	add	r2,r1
	tst	r5,r5
	bt	.Lread_noflag
	add	#34,r1
.Lread_noflag:
	! redirección opcional de un rango de la ROM a otra copia en el disco (toggle de audio; ver intro_blk). sel = 0: sin cambios.
	mov.l	.Lintro,r2
	mov.l	@(4,r2),r3			! sel
	tst	r3,r3
	bt	.Lread_nointro
	mov.l	@(8,r2),r0			! lo (FAD)
	cmp/hs	r0,r1
	bf	.Lread_nointro			! FAD < lo
	mov.l	@(12,r2),r0			! hi (FAD)
	cmp/hs	r0,r1
	bt	.Lread_nointro			! FAD >= hi
	shll2	r3
	add	r3,r2
	mov.l	@(12,r2),r0			! delta[sel] (sel 1 -> +16, sel 2 -> +20)
	add	r0,r1				! FAD de la copia elegida
.Lread_nointro:
	mov.l	r1,@r15				! params[0] = FAD
	mov.l	.Lc7ff,r2			! sectores = ceil(largo / 2048)
	add	r10,r2
	shlr8	r2
	shlr2	r2
	shlr	r2
	mov.l	r2,@(4,r15)
	mov	r4,r0				! purga de caché salvo en P2 (0xA...) y P4 (0xE...)
	shlr16	r0
	shlr8	r0
	shlr2	r0
	shlr2	r0
	cmp/eq	#10,r0
	bt	.Lread_nopurge
	cmp/eq	#14,r0
	bt	.Lread_nopurge
	mov	r9,r4
	mov.l	.Lpurge,r0
	jsr	@r0
	mov	r10,r5
.Lread_nopurge:
	mov.l	.Llenstore,r0
	mov.l	r10,@r0				! [0x8C121E60] = largo
	mov	#0,r0
	mov.l	r0,@(8,r15)
	mov.l	r0,@(12,r15)
	mov.l	.Lvec_a,r8
	mov.l	@r8,r8				! entrada del BIOS
	mov	#28,r4				! DMAREAD_STREAM
	mov	r15,r5
	jsr	@r8
	mov	#0,r7
	tst	r0,r0
	bt	.Lread_m4			! el BIOS no aceptó el pedido
	mov.l	r0,@(16,r15)
	mov.l	.Lid,r1
	mov.l	r0,@r1				! id para poll()
	mov.l	.Lflag_a,r1
	mov	#1,r2
	mov.l	r2,@r1				! DMA activo = 1
.Lread_wait:
	jsr	@r8
	mov	#2,r7				! mainloop
	mov.l	@(16,r15),r4
	mov	r15,r5
	jsr	@r8
	mov	#1,r7				! consultar
	cmp/eq	#3,r0				! 3 = streaming: listo para la transferencia
	bt	.Lread_go
	cmp/eq	#1,r0				! 1 procesando, 4 ocupado: seguir esperando
	bt	.Lread_wait
	cmp/eq	#4,r0
	bt	.Lread_wait
	mov.l	.Lflag_a,r1			! cualquier otro estado es un fallo
	mov	#0,r2
	mov.l	r2,@r1
	bra	.Lread_exit
	mov	#-4,r0
.Lread_go:
	mov.l	r9,@r15				! transferencia: {destino, largo}
	mov.l	r10,@(4,r15)
	mov.l	@(16,r15),r4
	mov	r15,r5
	jsr	@r8
	mov	#6,r7
	bra	.Lread_exit
	mov	#0,r0
.Lread_m4:
	bra	.Lread_exit
	mov	#-4,r0
.Lread_m3:
	bra	.Lread_exit
	mov	#-3,r0
.Lread_m1:
	mov	#-1,r0
.Lread_exit:
	add	#20,r15
	mov.l	@r15+,r10
	mov.l	@r15+,r9
	mov.l	@r15+,r8
	lds.l	@r15+,pr
	rts
	nop
	.align	2
.Lflag_a:	.long	0x8c148150
.Lpurge:	.long	0x8c04eb9a
.Llenstore:	.long	0x8c121e60
.Lgap1:		.long	0x08000000
.Lgap2:		.long	0x10000000
.Lgap3:		.long	0x18000000
.Lhole:		.long	0x02000000
.Lbase:		.long	0x0000b18a
.Lintro:	.long	0x8c03f1b0
.Lc7ff:		.long	0x000007ff
.Lvec_a:	.long	0x8c0000c0
.Lid:		.long	id_slot
read_end:

! ---------------------------------------------------------------- enganches del juego
	.org 0x2f364
	bra	reset				! dma_abort -> reiniciar la unidad
	nop
	.org 0x2f374
	bra	poll				! dma_abort_if_idle -> poll
	nop
hooks_end:
