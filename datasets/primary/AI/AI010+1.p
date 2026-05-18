% File     : AI010+1
% Domain   : Hand-crafted
% Status   : Theorem

fof(wide_funnel_tower, conjecture,
    ( ( ( e1 | e2 | e3 | e4 | e5 | e6 | e7 | e8 )
      & ( e1 => start ) & ( e2 => start ) & ( e3 => start ) & ( e4 => start )
      & ( e5 => start ) & ( e6 => start ) & ( e7 => start ) & ( e8 => start )
      & ( start => step1 ) & ( step1 => step2 )
      & ( step2 => step3 ) & ( step3 => step4 )
      & ( step4 => finish ) )
   => finish ) ).
