% File     : AI004+1
% Domain   : Hand-crafted
% Status   : Theorem

fof(quant_chain_disjunctive_witness, conjecture,
    ( ( ! [X] : ( ( p(X) | q(X) ) => r(X) )
      & ! [X] : ( r(X) => s(X) )
      & ! [X] : ( s(X) => t(X) )
      & ! [X] : ( t(X) => u(X) )
      & ( p(a) | q(a) ) )
   => u(a) ) ).
