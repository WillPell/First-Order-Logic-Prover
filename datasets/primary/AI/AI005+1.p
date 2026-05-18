% File     : AI005+1
% Domain   : Hand-crafted
% Status   : Theorem

fof(multi_witness_shared_chain, conjecture,
    ( ( ! [X] : ( p(X) => q(X) )
      & ! [X] : ( q(X) => r(X) )
      & ! [X] : ( r(X) => s(X) )
      & p(a) & p(b) & p(c) )
   => ( s(a) & s(b) & s(c) ) ) ).
