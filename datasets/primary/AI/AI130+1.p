% File     : AI130+1
% Domain   : Hand-crafted
% Status   : Theorem

fof(ai130_1, conjecture,
    ( ( ( ( a1 | a2 | a3 | a4 | a5 ) & ( b1 | b2 | b3 | b4 | b5 ) ) & ( a1 => x ) & ( a2 => x ) & ( a3 => x ) & ( a4 => x ) & ( a5 => x ) & ( b1 => y ) & ( b2 => y ) & ( b3 => y ) & ( b4 => y ) & ( b5 => y ) & ( ( x & y ) => meet ) & ( meet => step1 ) & ( step1 => step2 ) & ( step2 => step3 ) & ( step3 => step4 ) & ( step4 => step5 ) & ( step5 => step6 ) & ( step6 => step7 ) ) => step7 ) ).
