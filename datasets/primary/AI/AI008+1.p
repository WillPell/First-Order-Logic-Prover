% File     : AI008+1
% Domain   : Hand-crafted
% Status   : Theorem

fof(branching_negation_pair_leaves, conjecture,
    ( ( ( a | b | c )
      & ( a => ( prop & ~prop ) )
      & ( b => ( prop & ~prop ) )
      & ( c => ( prop & ~prop ) ) )
   => anything ) ).
