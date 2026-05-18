% File     : AI003+1
% Domain   : Hand-crafted
% Status   : Theorem

fof(diamond_2x2_with_chain, conjecture,
    ( ( ( ( p | q ) & ( r | s ) )
      & ( p => x ) & ( q => x )
      & ( r => y ) & ( s => y )
      & ( ( x & y ) => z1 )
      & ( z1 => z2 ) & ( z2 => z3 ) & ( z3 => z4 ) )
   => z4 ) ).
