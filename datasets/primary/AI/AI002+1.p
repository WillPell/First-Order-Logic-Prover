% File     : AI002+1
% Domain   : Hand-crafted
% Status   : Theorem

fof(disjunctive_funnel_6_chain_7, conjecture,
    ( ( ( a1 | a2 | a3 | a4 | a5 | a6 )
      & ( a1 => b ) & ( a2 => b ) & ( a3 => b )
      & ( a4 => b ) & ( a5 => b ) & ( a6 => b )
      & ( b => c ) & ( c => d ) & ( d => e )
      & ( e => f ) & ( f => g ) & ( g => h ) )
   => h ) ).
