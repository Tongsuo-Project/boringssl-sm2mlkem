// Test-only SysV AMD64 ABI probe for 3-argument crypto primitive.
// No production linkage. Use this to call optimized field or point assembly
// functions directly and check preservation of nonvolatile GPRs.
.text
.globl sm2_abi_probe
.type sm2_abi_probe,@function
sm2_abi_probe:
    push %rbp
    push %rbx
    push %r12
    push %r13
    push %r14
    push %r15
    sub $8,%rsp
    mov %rdi,%rax
    mov %rsi,%rdi
    mov %rdx,%rsi
    mov %rcx,%rdx
    mov $0x11223344,%ebp
    mov $0x55667788,%ebx
    mov $0x0badf00d,%r12d
    mov $0x12345678,%r13d
    mov $0x23456789,%r14d
    mov $0x3456789a,%r15d
    call *%rax
    xor %eax,%eax
    cmp $0x11223344,%rbp
    jne .Ldone
    cmp $0x55667788,%rbx
    jne .Ldone
    cmp $0x0badf00d,%r12
    jne .Ldone
    cmp $0x12345678,%r13
    jne .Ldone
    cmp $0x23456789,%r14
    jne .Ldone
    cmp $0x3456789a,%r15
    jne .Ldone
    mov $1,%eax
.Ldone:
    add $8,%rsp
    pop %r15
    pop %r14
    pop %r13
    pop %r12
    pop %rbx
    pop %rbp
    ret
.size sm2_abi_probe,.-sm2_abi_probe
.section .note.GNU-stack,"",@progbits
