% File     : AI006+1
% Domain   : Hand-crafted
% Status   : Theorem

fof(nested_case_analysis_4_leaves, conjecture,
    ( ( ( ( h1 | h2 ) & ( h3 | h4 ) )
      & ( h1 => key ) & ( h2 => key )
      & ( h3 => key ) & ( h4 => key )
      & ( key => fact1 )
      & ( fact1 => fact2 )
      & ( fact2 => goal ) )
   => goal ) ).
