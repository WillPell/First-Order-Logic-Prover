% File     : AI001+1
% Domain   : Hand-crafted
% Status   : Theorem

fof(disjunctive_funnel_4_chain_5, conjecture,
    ( ( ( p1 | p2 | p3 | p4 )
      & ( p1 => q ) & ( p2 => q ) & ( p3 => q ) & ( p4 => q )
      & ( q => r ) & ( r => s ) & ( s => t ) & ( t => u ) )
   => u ) ).
